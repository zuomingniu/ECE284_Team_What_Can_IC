"""Build the two fixed-pin corelets and check the RTL workload."""
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

SCRIPTS = Path(__file__).resolve().parent
HERE = Path(os.environ.get("ECE284_AB_WORKDIR", SCRIPTS / "build")).resolve()
REPO = SCRIPTS.parents[2]
FPGA = REPO / "Part4_docs/fpga"
ALPHA = REPO / "Part3_Alphas/alpha1/hardware"
QUARTUS = Path(os.environ.get("QUARTUS_BIN") or
               Path(shutil.which("quartus_sh.exe") or "quartus_sh.exe").parent).resolve()
PORTS = {"clk", "reset", "inst", "l0_in", "sfp_in", "sfp_clear", "sfp_relu", "pmem_from_sfp"}
MODES = ("gate_off", "gate_on")


def run(command, cwd, log_name, timeout):
    label = f"{cwd.name}/{log_name}"
    print(f"Starting {label}", flush=True)
    log = cwd / log_name
    with log.open("w", encoding="utf-8") as file:
        result = subprocess.run([str(arg) for arg in command], cwd=cwd, stdout=file,
                                stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        details = log.read_text(encoding="utf-8", errors="replace").splitlines()[-70:]
        raise RuntimeError(f"{label} returned {result.returncode}\n" + "\n".join(details))
    print(f"Passed {label}", flush=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, text):
    path.write_text(text, encoding="ascii", newline="\n")


def wrap_generate(text, name):
    beginning = "  for ("
    ending = "  end\nendmodule" if name == "mac_row.v" else "  end\n\n  always"
    if text.count(beginning) != 1 or text.count(ending) != 1:
        raise ValueError(f"Unexpected module-level generate structure in {name}")
    return text.replace(beginning, "  generate\n" + beginning).replace(
        ending, ending.replace("  end\n", "  end\n  endgenerate\n", 1)
    )


def prepare_pair():
    for mode in MODES:
        if (HERE / mode).exists():
            raise SystemExit(f"{HERE / mode} already exists. Use a fresh ECE284_AB_WORKDIR.")
    qsf = (FPGA / "alpha_corelet.qsf").read_text(encoding="ascii")
    pattern = r"^set_global_assignment -name SYSTEMVERILOG_FILE (\S+)$"
    original_sources = re.findall(pattern, qsf, re.M)
    assert len(original_sources) == 13
    qsf = re.sub(pattern, lambda m: f"set_global_assignment -name SYSTEMVERILOG_FILE "
                                  f"hdl/{Path(m[1]).name}", qsf, flags=re.M)
    qsf = qsf.replace("# No VCD/SAF overrides: unspecified input data activity is 20% of its clock rate.",
                      "# Default for inputs without annotated activity.")
    qsf += "\nset_global_assignment -name SEED 1\n"
    qsf += "set_global_assignment -name NUM_PARALLEL_PROCESSORS 2\n"
    pins = (SCRIPTS / "matched_pins.qsf").read_text(encoding="ascii")
    tb = (ALPHA / "verilog/core_tb.v").read_text(encoding="ascii")
    tb = tb.replace("$dumpvars(0, core_tb);", "$dumpvars(0, dut.datapath);")
    start = "            stage_start = cycles;"
    stop = '            $fdisplay(metrics_fd, "%0d,%0d,%0d,%0d,%0d,%0d",'
    assert tb.count(start) == tb.count(stop) == 1
    tb = tb.replace(start, start + '\n            if (job == 1 && phase == 1) '
                                    '$display("POWER_START_NS=%0d", $time);')
    tb = tb.replace(stop, '            if (job == 1 && phase == 67) '
                          '$display("POWER_END_NS=%0d", $time);\n' + stop)
    new_sources = {"mac_tile.v", "corelet.v", "mac_row.v", "mac_array.v"}
    for gate, mode in enumerate(MODES):
        case = HERE / mode
        hdl = case / "hdl"
        hdl.mkdir(parents=True)
        for entry in original_sources:
            name = Path(entry).name
            source = (ALPHA / "verilog" / name) if name in new_sources else (FPGA / entry).resolve()
            content = source.read_text(encoding="ascii")
            if name in {"mac_row.v", "mac_array.v"}:
                content = wrap_generate(content, name)
            write(hdl / name, content)
        write(case / "power_ab.qpf", 'QUARTUS_VERSION = "19.1"\nPROJECT_REVISION = "power_ab"\n')
        write(case / "power_ab.qsf", qsf + f"set_parameter -name ZERO_WEIGHT_GATING {gate}\n\n" + pins)
        shutil.copyfile(FPGA / "vanilla_corelet.sdc", case / "vanilla_corelet.sdc")
        for name in ("core.v", "sram_32b_w2048.v", "sram_128b_w2048.v"):
            shutil.copyfile(ALPHA / "verilog" / name, case / name)
        for source in [*sorted((ALPHA / "sim").glob("*.txt")), ALPHA / "sim/case_config.vh"]:
            shutil.copyfile(source, case / source.name)
        write(case / "core_tb.v", tb)
    return [Path(source).name for source in original_sources]


def normalized_vcd(case):
    """Emit the same activity with corelet as the top-level scope."""
    levels = []
    pin_codes = {}
    activity = hashlib.sha256()
    current_time = 0
    seen = {}
    grouping = {}
    flags = 0

    def record_pin_events():
        for name, value in sorted(grouping.items()):
            if seen.get(name) != value:
                activity.update(f"{current_time}:{name}:{value}\n".encode("ascii"))
                seen[name] = value
        grouping.clear()

    with (case / "core_tb.vcd").open(encoding="ascii") as source, \
            (case / "activity.vcd").open("w", encoding="ascii", newline="\n") as target:
        for line in source:
            fields = line.split()
            if fields and fields[0] == "$scope":
                levels.append(fields[2])
                if len(levels) <= 2:
                    continue
                if len(levels) == 3:
                    assert levels == ["core_tb", "dut", "datapath"], levels
                    line = "$scope module corelet $end\n"
            elif fields and fields[0] == "$upscope":
                levels.pop()
                if len(levels) < 2:
                    continue
            elif fields and fields[0] == "$var":
                name, code = fields[4], fields[3]
                if name == "weight_nonzero_q":
                    flags += 1
                if len(levels) == 3 and name in PORTS:
                    pin_codes[code] = name
            elif fields and fields[0] == "$enddefinitions":
                target.write(line)
                break
            target.write(line)
        assert set(pin_codes.values()) == PORTS, pin_codes
        for line in source:
            target.write(line)
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                record_pin_events()
                current_time = int(stripped[1:])
            elif stripped[0] in "01xz":
                if stripped[1:] in pin_codes:
                    grouping[pin_codes[stripped[1:]]] = stripped[0]
            elif stripped[0] in "bBrR":
                value, code = stripped.split()
                if code in pin_codes:
                    grouping[pin_codes[code]] = value
        record_pin_events()
    return activity.hexdigest(), flags


def do_mode(gate, names):
    case = HERE / MODES[gate]
    run(["iverilog", "-g2012", "-s", "core_tb",
         f"-Pcore_tb.ZERO_WEIGHT_GATING={gate}", "-Pcore_tb.OVERLAP_WEIGHT_FILL=0",
         "-o", "rtl.vvp", *[f"hdl/{name}" for name in names],
         "core.v", "sram_32b_w2048.v", "sram_128b_w2048.v", "core_tb.v"],
        case, "iverilog.log", 120)
    run(["vvp", "rtl.vvp", "+WAVES"], case, "rtl.log", 150)
    simlog = (case / "rtl.log").read_text(encoding="ascii")
    assert "Data matched" in simlog
    start, end = (int(re.search(f"POWER_{edge}_NS=(\\d+)", simlog)[1])
                  for edge in ("START", "END"))
    with (case / "cycles.csv").open(newline="") as fh:
        schedule = list(csv.DictReader(fh))
    cycles = [sum(int(s["cycles"]) for s in schedule
                  if int(s["job"]) == job and s["stage"] not in {"8", "50"}) for job in range(2)]
    assert cycles == [990, 990]
    input_hash, flags = normalized_vcd(case)
    assert flags == gate * 64
    evidence = dict(start_ns=start, end_ns=end, work_cycles=cycles, weight_flags=flags,
                    port_trace_sha256=input_hash,
                    schedule_sha256=digest((case / "cycles.csv").read_bytes()),
                    output_sha256=[digest((case / f"result_{i}.txt").read_bytes()) for i in range(2)])
    (case / "stimulus_check.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    run([QUARTUS / "quartus_sh.exe", "--flow", "compile", "power_ab", "-c", "power_ab"],
        case, "compile.log", 900)
    return evidence


def verify_stimulus():
    pair = [json.loads((HERE / mode / "stimulus_check.json").read_text()) for mode in MODES]
    for field in pair[0]:
        if field != "weight_flags":
            assert pair[0][field] == pair[1][field], (field, pair)
    (HERE / "matched_stimulus.json").write_text(json.dumps(pair, indent=2) + "\n", encoding="utf-8")
    return pair


def verify_pins():
    settings = (SCRIPTS / "matched_pins.qsf").read_text(encoding="ascii")
    expected = {port: pin for pin, port in
                re.findall(r'^set_location_assignment PIN_(\w+) -to "([^"]+)"$', settings, re.M)}
    assert len(expected) == len(set(expected.values())) == 199
    for mode in MODES:
        report = (HERE / mode / "output_files/power_ab.pin").read_text(encoding="ascii")
        actual = dict(re.findall(r"^(\S+)\s*:\s*([A-Z]+\d+)\s*:\s*input\s*:", report, re.M))
        assert {port: actual.get(port) for port in expected} == expected, mode


if __name__ == "__main__":
    if not (QUARTUS / "quartus_sh.exe").is_file():
        raise SystemExit("Set QUARTUS_BIN to the Quartus Prime 19.1 bin64 directory.")
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            raise SystemExit(f"Add {tool} to PATH.")
    sources = prepare_pair()
    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(lambda gate: do_mode(gate, sources), range(2)))
    verify_stimulus()
    verify_pins()
    print("Matched RTL workloads and 199 physical input pins", flush=True)
