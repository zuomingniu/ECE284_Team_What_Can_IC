"""Compare weight-load/activation-fill overlap with and without PE gating."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from measure_weight_gating import RTL, SIM, UNIT_TESTS, WEIGHT_NAMES, command, prep_case, read_words, run_case

MODES = {"baseline": (False, False), "gating": (True, False),
         "overlap": (False, True), "both": (True, True)}
LEGACY_CASES = {
    "signed_limits": (4, 4, 3, 1, 284, True, 0, 0),
    "rectangle": (3, 5, 3, 1, 285, False, 0, 0),
    "kernel1": (3, 3, 1, 0, 286, False, 0, 0),
    "fifo_capacity": (6, 6, 3, 1, 287, False, 0, 0),
    "single_word": (1, 1, 1, 0, 288, False, 0, 0),
    "sparse_words": (6, 6, 3, 1, 289, False, 0.5, 0.7),
    "zero_input": (4, 4, 3, 1, 290, False, 1, 0),
}
WAIT_CYCLES = 18
DESIGN_SOURCES = [str((SIM / line).resolve()) for line in (SIM / "filelist").read_text().splitlines()
                  if line.strip() and not line.endswith("/core_tb.v")]


def write_words(path, words, width):
    path.write_text("".join(f"{word:0{width}b}\n" for word in words), encoding="ascii")


def write_golden(case, inputs, weights, ph, pw, kernel):
    activations = [[(word >> (4*ci)) & 15 for ci in range(8)] for word in inputs]
    # Recover the signed weight lanes from the same binary words supplied to RTL.
    coefficients = [[(((word >> (4*ci)) + 8) & 15) - 8 for ci in range(8)]
                    for word in weights]
    golden = []
    for y in range(ph - kernel + 1):
        for x in range(pw - kernel + 1):
            channels = []
            for co in range(8):
                value = sum(a*w for dy in range(kernel) for dx in range(kernel)
                            for a, w in zip(activations[(y+dy)*pw + x+dx],
                                            coefficients[(dy*kernel + dx)*8 + co]))
                channels.append(max(0, value))
            golden.append(sum(value << (16*co) for co, value in enumerate(channels)))
    write_words(case / "psum.txt", golden, 128)


def prepare_case(case, name):
    if name in ("team_handoff", "one_nonzero_word"):
        prep_case(case, "trained")
        if name == "one_nonzero_word":
            inputs = [0]*36
            inputs[2*6 + 2] = 0x19B2ECEF
            weights = [word for filename in WEIGHT_NAMES
                       for word in read_words(case / filename, 32, 8)]
            write_words(case / "activation.txt", inputs, 32)
            write_golden(case, inputs, weights, 6, 6, 3)
        return

    case.mkdir()
    h, w, kernel, pad, seed, stress, zero_words, zero_values = LEGACY_CASES[name]
    cfg = (SIM / "case_config.vh").read_text()
    for key, value in {"ACT_H": h, "ACT_W": w, "KERNEL": kernel, "PAD": pad}.items():
        cfg = re.sub(rf"{key} = \d+;", f"{key} = {value};", cfg)
    (case / "case_config.vh").write_text(cfg, encoding="ascii")
    rng = random.Random(seed)
    ph, pw = h + 2*pad, w + 2*pad
    inputs = []
    for y in range(ph):
        for x in range(pw):
            if not (pad <= y < ph-pad and pad <= x < pw-pad) or (
                    zero_words and rng.random() < zero_words):
                inputs.append(0)
            else:
                lanes = [15 if stress else
                         0 if zero_values and rng.random() < zero_values else rng.randrange(16)
                         for _ in range(8)]
                inputs.append(sum(value << (4*ci) for ci, value in enumerate(lanes)))
    weights = []
    stress_weights = [-8, 7, 0, -7, 1, -1, 6, -6]
    for tap in range(kernel**2):
        for co in range(8):
            lanes = ([stress_weights[co]]*8 if stress
                     else [rng.randrange(-8, 8) for _ in range(8)])
            weights.append(sum((value & 15) << (4*ci) for ci, value in enumerate(lanes)))
        write_words(case / f"weight_kij{tap}.txt", weights[-8:], 32)
    write_words(case / "activation.txt", inputs, 32)
    write_golden(case, inputs, weights, ph, pw, kernel)


def compare_case(name, root, iverilog, vvp, published_cycles):
    case = root / name
    prepare_case(case, name)
    ref, ref_schedule, ref_outputs = run_case(case, False, iverilog, vvp)
    jobs = len(ref_outputs)
    if jobs != 2 or ref["work_cycles_per_job"] != [published_cycles]*jobs:
        raise RuntimeError(f"{name}: unexpected starting schedule: {ref['work_cycles_per_job']}")
    work_cycles, weight_load_cycles = {}, {}
    active_taps = [sum(row["job"] == str(job) and row["stage"] == "2" for row in ref_schedule)
                   for job in range(jobs)]
    stage_fields = ("job", "stage", "kernel")
    gating_activity = {}
    for mode, (gating, overlap) in MODES.items():
        if mode == "baseline":
            evidence, schedule, outputs = ref, ref_schedule, ref_outputs
        else:
            evidence, schedule, outputs = run_case(case, gating, iverilog, vvp, overlap=overlap)
        if outputs != ref_outputs or evidence["verified"] != ref["verified"]:
            raise RuntimeError(f"{name}/{mode}: changes in RTL output or verification")
        if len(schedule) != len(ref_schedule):
            raise RuntimeError(f"{name}/{mode}: changed stage sequence")
        for before, after in zip(ref_schedule, schedule):
            stage = tuple(after[field] for field in stage_fields)
            if stage != tuple(before[field] for field in stage_fields):
                raise RuntimeError(f"{name}/{mode}: changed stage sequence at {stage}")
            expected = WAIT_CYCLES if overlap and before["stage"] == "2" else 0
            if int(before["cycles"]) - int(after["cycles"]) != expected:
                raise RuntimeError(f"{name}/{mode}: unexpected cycle count at {stage}")
        if (evidence["execute_samples"] != ref["execute_samples"] or
                evidence["execute_zero_weight_samples"] != ref["execute_zero_weight_samples"]):
            raise RuntimeError(f"{name}/{mode}: changed PE execute samples")
        gating_activity[mode] = evidence["execute_zero_weight_activation_flips"]
        work_cycles[mode] = evidence["work_cycles_per_job"]
        weight_load_cycles[mode] = [
            sum(int(row["cycles"]) for row in schedule
                if row["job"] == str(job) and row["stage"] == "2") for job in range(jobs)
        ]
    if gating_activity["gating"] or gating_activity["both"]:
        raise RuntimeError(f"{name}: weight gating is not suppressing zero-weight operands")
    if name == "team_handoff" and not gating_activity["overlap"]:
        raise RuntimeError("trained case must exercise zero-weight activity before gating")
    return {
        "work_cycles_per_job": work_cycles,
        "saved_cycles_per_job": [before - after for before, after
                                 in zip(work_cycles["baseline"], work_cycles["both"])],
        "active_taps_per_job": active_taps,
        "weight_load_cycles_per_job": weight_load_cycles,
        "zero_weight_activation_flips": gating_activity,
        "output_sha256_per_job": [hashlib.sha256(output).hexdigest() for output in ref_outputs],
        "verification": ref["verified"],
    }


def check_assertion(root, iverilog, vvp):
    case = root / "missing_weight_load"
    prepare_case(case, "team_handoff")
    source = (RTL / "core_tb.v").read_text()
    original = "l0_rd = 1; load = 1;"
    if source.count(original) != 1:
        raise RuntimeError("expected one weight-load command")
    mutant = case / "core_tb.v"
    mutant.write_text(source.replace(original, "l0_rd = 1; load = 0;"), encoding="utf-8")
    command([iverilog, "-g2012", "-s", "core_tb", "-Pcore_tb.OVERLAP_WEIGHT_FILL=1",
             "-I", str(case), "-o", "fault.vvp", *DESIGN_SOURCES, str(mutant)], case)
    failed = subprocess.run([vvp, "fault.vvp"], cwd=case, capture_output=True, text=True, timeout=120)
    hit = next((line for line in failed.stdout.splitlines()
                if "PE execute before weight latch:" in line), None)
    if not failed.returncode or hit is None:
        raise RuntimeError(f"missing-weight fault was not caught by the PE check\n{failed.stdout}")
    return hit.split("PE execute before weight latch: ", 1)[1]


def run_units(root, iverilog, vvp):
    result = {}
    for unit in ("fifo", "sfp"):
        command([iverilog, "-g2012", "-s", f"{unit}_tb", "-o", f"{unit}.vvp",
                 *DESIGN_SOURCES, str(UNIT_TESTS / f"{unit}_tb.v")], root)
        passed = f"PASS {unit.upper()}"
        if passed not in command([vvp, f"{unit}.vvp"], root):
            raise RuntimeError(f"did not see {passed}")
        result[unit] = "PASS"
        print(passed, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the measured results as JSON")
    args = parser.parse_args()
    iverilog, vvp = shutil.which("iverilog"), shutil.which("vvp")
    if not iverilog or not vvp:
        parser.error("iverilog and vvp must be on PATH")
    ablation = json.loads((SIM.parents[1] / "results" / "ablation.json").read_text())
    published = next(row["regression"] for row in ablation if row["label"] == "+ pipelined SFU")
    published["one_nonzero_word"] = 695
    with TemporaryDirectory(prefix="ece_weight_fill_") as temp:
        root = Path(temp)
        result = {"simulator": command([iverilog, "-V"], root).splitlines()[0],
                  "unit_tests": run_units(root, iverilog, vvp), "cases": {}}
        for name in ("team_handoff", *LEGACY_CASES, "one_nonzero_word"):
            case = compare_case(name, root, iverilog, vvp, published[name])
            result["cases"][name] = case
            cycles = case["work_cycles_per_job"]
            print(f"{name}: PASS (4 modes, 2 jobs each), "
                  f"work/job {cycles['baseline']} -> {cycles['both']}", flush=True)
        result["missing_weight_assertion"] = check_assertion(root, iverilog, vvp)
        print(f"PASS missing-weight fault: {result['missing_weight_assertion']}")
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
