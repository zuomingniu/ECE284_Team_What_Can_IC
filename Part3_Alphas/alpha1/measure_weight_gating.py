"""Reproduce the zero-weight PE gating comparison with Icarus Verilog."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SIM = HERE / "hardware" / "sim"
RTL = SIM.parent / "verilog"
UNIT_TESTS = SIM.parent / "unit_tests"
KERNEL, CHANNELS, OUT_SIZE = 3, 8, 4
PADDED_SIZE = OUT_SIZE + KERNEL - 1
WEIGHT_NAMES = [f"weight_kij{tap}.txt" for tap in range(KERNEL**2)]
TRACE_FIELDS = (
    "execute_samples", "execute_zero_weight_samples", "execute_activation_flips",
    "execute_zero_weight_activation_flips", "all_activation_flips",
    "all_east_flips", "all_weight_flips",
)


def command(args, cwd):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f"{args[0]} exited with {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout


def read_words(path, width, count):
    words = [int(line, 2) for line in path.read_text().splitlines()
             if re.fullmatch(f"[01]{{{width}}}", line.strip())]
    if len(words) != count:
        raise ValueError(f"{path.name}: expected {count} words, received {len(words)}")
    return words


def prep_case(target, case):
    target.mkdir()
    for name in ("activation.txt", "case_config.vh", "psum.txt", *WEIGHT_NAMES):
        shutil.copyfile(SIM / name, target / name)
    if case == "trained":
        return

    # Same fixed activation map and schedule as the trained case. A dense,
    # mixed-sign control checks that all nonzero PEs stay transparent.
    activations = read_words(target / "activation.txt", 32, PADDED_SIZE**2)
    weights = [
        [[0 if case == "all_zero" else (-8 if (tap + co + ci) % 3 == 0 else 7)
          for ci in range(CHANNELS)] for co in range(CHANNELS)]
        for tap in range(KERNEL**2)
    ]
    for name, tap in zip(WEIGHT_NAMES, weights):
        packed = [sum((w & 15) << (4*ci) for ci, w in enumerate(row)) for row in tap]
        (target / name).write_text("".join(f"{v:032b}\n" for v in packed), encoding="ascii")

    # Independent direct convolution over signed weights and unsigned lanes.
    golden = []
    for y in range(OUT_SIZE):
        for x in range(OUT_SIZE):
            word = 0
            for co in range(CHANNELS):
                value = 0
                for tap, weight in enumerate(weights):
                    dy, dx = divmod(tap, KERNEL)
                    activation = activations[(y+dy)*PADDED_SIZE + x+dx]
                    value += sum(((activation >> (4*ci)) & 15)*w
                                 for ci, w in enumerate(weight[co]))
                word |= max(value, 0) << (16*co)
            golden.append(f"{word:0128b}\n")
    (target / "psum.txt").write_text("".join(golden), encoding="ascii")


def run_case(case_dir, enabled, iverilog, vvp, *, overlap=False):
    sources = [(SIM / f).resolve() for f in (SIM / "filelist").read_text().splitlines() if f.strip()]
    command([iverilog, "-g2012", "-s", "core_tb", "-DWEIGHT_GATING_TRACE",
             f"-Pcore_tb.ZERO_WEIGHT_GATING={int(enabled)}",
             f"-Pcore_tb.OVERLAP_WEIGHT_FILL={int(overlap)}",
             "-I", str(case_dir), "-I", str(SIM), "-o", "gate.vvp", *map(str, sources)], case_dir)
    log = command([vvp, "gate.vvp"], case_dir)
    if "Data matched" not in log:
        raise RuntimeError(f"Core regression did not finish\n{log}")

    rows = [list(map(int, line.split()[1:])) for line in log.splitlines()
            if line.startswith("WEIGHT_GATE_TILE ")]
    expected_tiles = {(row, col) for row in range(1, 9) for col in range(1, 9)}
    if len(rows) != 64 or {(r[0], r[1]) for r in rows} != expected_tiles:
        raise RuntimeError("Expected one activity record per PE")
    totals = {name: sum(row[i+2] for row in rows) for i, name in enumerate(TRACE_FIELDS)}

    with (case_dir / "cycles.csv").open(newline="") as file:
        schedule = list(csv.DictReader(file))
    jobs = sorted({int(row["job"]) for row in schedule})
    work = [sum(int(row["cycles"]) for row in schedule
                if int(row["job"]) == job and row["stage"] not in ("8", "50")) for job in jobs]
    outputs = [(case_dir / f"result_{job}.txt").read_bytes() for job in jobs]
    evidence = {
        "work_cycles_per_job": work,
        "verified": [line for line in log.splitlines()
                     if line.startswith(("PASS job=", "PASS checks:", "STATS job="))],
        **totals,
    }
    return evidence, schedule, outputs


def compare(case, root, iverilog, vvp):
    off_dir, on_dir = root / f"{case}_off", root / f"{case}_on"
    prep_case(off_dir, case)
    shutil.copytree(off_dir, on_dir)
    off, off_cycles, off_outputs = run_case(off_dir, False, iverilog, vvp)
    on, on_cycles, on_outputs = run_case(on_dir, True, iverilog, vvp)

    if off_cycles != on_cycles or off_outputs != on_outputs or off["verified"] != on["verified"]:
        raise RuntimeError(f"{case}: gating changed the schedule or verification")
    for key in ("execute_samples", "execute_zero_weight_samples", "all_east_flips", "all_weight_flips"):
        if off[key] != on[key]:
            raise RuntimeError(f"{case}: gating changed {key}")
    if (on["execute_zero_weight_activation_flips"] != 0 or
            on["execute_activation_flips"] != off["execute_activation_flips"] -
            off["execute_zero_weight_activation_flips"]):
        raise RuntimeError(f"{case}: changes outside the zero-weight execute samples")

    names = ("activation.txt", "psum.txt", "case_config.vh", *WEIGHT_NAMES)
    weight_words = [word for name in WEIGHT_NAMES
                    for word in read_words(off_dir / name, 32, CHANNELS)]
    zero_weights = sum(((word >> (4*lane)) & 15) == 0
                       for word in weight_words for lane in range(CHANNELS))
    return {
        "zero_weight_coefficients": zero_weights,
        "weight_coefficients": len(weight_words)*CHANNELS,
        "off": off, "on": on,
        "output_sha256_per_job": [hashlib.sha256(v).hexdigest() for v in off_outputs],
        "input_sha256": {n: hashlib.sha256((off_dir / n).read_bytes()).hexdigest() for n in names},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the measured results as JSON")
    args = parser.parse_args()
    iverilog, vvp = shutil.which("iverilog"), shutil.which("vvp")
    if not iverilog or not vvp:
        parser.error("iverilog and vvp must be on PATH")
    with TemporaryDirectory(prefix="ece_weight_gate_") as temp:
        root = Path(temp)
        result = {"simulator": command([iverilog, "-V"], root).splitlines()[0], "cases": {}}
        for case in ("trained", "dense_signed", "all_zero"):
            paired = compare(case, root, iverilog, vvp)
            off, on = paired["off"], paired["on"]
            print(f"{case}: PASS, work/job {off['work_cycles_per_job']}, "
                  f"execute A flips {off['execute_activation_flips']} -> {on['execute_activation_flips']}, "
                  f"all A flips {off['all_activation_flips']} -> {on['all_activation_flips']}")
            result["cases"][case] = paired
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
