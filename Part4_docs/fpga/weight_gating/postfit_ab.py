"""Simulate and analyze both fixed-pin Cyclone IV corelets."""
from concurrent.futures import ThreadPoolExecutor
import json
from itertools import islice
import re
import shutil

from hier_activity import make_hierarchy
from map_activity import map_header
from run_ab import HERE, MODES, QUARTUS, digest, normalized_vcd, run, write

LIBS = QUARTUS.parent / "eda" / "sim_lib"


def netlist_test(mode):
    case = HERE / mode
    gate_dir = case / "postfit"
    gate_dir.mkdir(exist_ok=True)
    run([QUARTUS / "quartus_eda.exe", "power_ab", "-c", "power_ab",
         "--simulation=on", "--functional=on", "--snapshot=final",
         "--tool=modelsim", "--format=verilog", "--flatten_buses=off",
         "--output_directory=postfit"],
        case, "eda.log", 180)
    (netlist,) = sorted(gate_dir.glob("*.vo"))
    for source in [*sorted(case.glob("*.txt")), case / "case_config.vh"]:
        shutil.copyfile(source, gate_dir / source.name)
    tb = (case / "core_tb.v").read_text(encoding="ascii")
    start = tb.index("    // Sample before the PE's register updates")
    end = tb.index("    // Controls change at the falling edge")
    tb = tb[:start] + tb[end:]
    tb, occurrences = re.subn(
        r"            for \(c=0; c<COLS; c=c\+1\)\n"
        r"                if \(fifo_words\[c\] !== 0\) \$fatal.+\n",
        "", tb,
    )
    assert occurrences == 1
    tb, occurrences = re.subn(
        r'        if \(STREAM_OFIFO\) begin\n            \$write\("Stream OFIFO depth=[\s\S]+?'
        r"\n        end\n", "", tb,
    )
    assert occurrences == 1
    write(gate_dir / "core_tb.v", tb)
    wrapper = (case / "core.v").read_text(encoding="ascii")
    wrapper, occurrences = re.subn(r"corelet #\([\s\S]*?\) datapath\(", "corelet datapath(", wrapper)
    assert occurrences == 1
    write(gate_dir / "core.v", wrapper)
    libs = [LIBS / name for name in ("altera_primitives.v", "220model.v", "altera_mf.v",
                                     "sgate.v", "cycloneiv_atoms.v")]
    run(["iverilog", "-g2012", "-s", "core_tb", "-Pcore_tb.OVERLAP_WEIGHT_FILL=0",
         "-o", "postfit.vvp", *libs, netlist.name, "core.v", "../sram_32b_w2048.v",
         "../sram_128b_w2048.v", "core_tb.v"], gate_dir, "iverilog.log", 180)
    run(["vvp", "postfit.vvp", "+WAVES"], gate_dir, "postfit.log", 300)
    simlog = (gate_dir / "postfit.log").read_text(encoding="ascii")
    expected = json.loads((case / "stimulus_check.json").read_text())
    assert "Data matched" in simlog, simlog[-1000:]
    for edge in ("start", "end"):
        assert f"POWER_{edge.upper()}_NS={expected[f'{edge}_ns']}" in simlog
    assert expected["schedule_sha256"] == digest((gate_dir / "cycles.csv").read_bytes())
    assert expected["output_sha256"] == [digest((gate_dir / f"result_{i}.txt").read_bytes())
                                         for i in range(2)]
    port_hash, _ = normalized_vcd(gate_dir)
    assert expected["port_trace_sha256"] == port_hash, (expected["port_trace_sha256"], port_hash)
    write(gate_dir / "validation.json", json.dumps({"same_ports_schedule_outputs_as_rtl": True,
                                                   "port_trace_sha256": port_hash}, indent=2) + "\n")
    print(f"{mode}: post-fit activity and outputs verified", flush=True)


def postfit_power(case, wave):
    qsf = case / "power_ab.qsf"
    assert (case / f"postfit/{wave}.vcd").is_file()
    evidence = json.loads((case / "stimulus_check.json").read_text())
    vcd = f"postfit/{wave}.vcd"
    original = qsf.read_text(encoding="ascii").split("set_global_assignment -name POWER_INPUT_FILE_NAME", 1)[0]
    write(qsf, original.rstrip() + f"""

set_global_assignment -name POWER_INPUT_FILE_NAME "{vcd}" -section_id {vcd}
set_global_assignment -name POWER_USE_INPUT_FILES ON
set_global_assignment -name POWER_INPUT_FILE_TYPE VCD -section_id {vcd}
set_global_assignment -name POWER_VCD_FILE_START_TIME "{evidence['start_ns']} ns" -section_id {vcd}
set_global_assignment -name POWER_VCD_FILE_END_TIME "{evidence['end_ns']} ns" -section_id {vcd}
set_instance_assignment -name POWER_READ_INPUT_FILE {vcd} -to corelet -entity corelet
""")
    run([QUARTUS / "quartus_pow.exe", "power_ab", "-c", "power_ab"],
        case, f"{wave}_power.log", 900)


def evaluate_pair_member(mode):
    case = HERE / mode
    netlist_test(mode)
    postfit_power(case, "activity")
    map_header(case)
    make_hierarchy(case / "postfit")
    postfit_power(case, "hier")
    with (case / "output_files/power_ab.pow.rpt").open(encoding="utf-8") as report:
        summary = "".join(islice(report, 650))
    assert "postfit/hier.vcd" in summary and "High: user provided sufficient toggle rate data" in summary, mode
    coverage = next(line for line in summary.splitlines() if "Toggle Rate from Simulation" in line)
    assert all("100.0%" in cell for cell in coverage.split(";")[4:6]), coverage
    for label in ("Core Dynamic Thermal Power Dissipation", "Total Thermal Power Dissipation"):
        result = next(line for line in summary.splitlines() if f"; {label}" in line)
        print(f"{mode}: {label}: {result.split(';')[2].strip()}", flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(evaluate_pair_member, MODES))
