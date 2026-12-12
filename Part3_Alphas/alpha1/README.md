# alpha1: streaming sparse dataflow

- **Idea**: A 16-word streaming output FIFO drains partial sums while the
  array runs. The testbench controller pipelines L0 and SFP operations,
  issues only the words inside each kernel position's valid output window,
  and skips words whose eight lanes are all zero.
- **Type**: hardware. The streaming OFIFO changes the corelet; the other
  steps change the schedule in `core_tb.v`, which acts as the controller.
- **Files**:
  - `hardware/verilog/` and `hardware/sim/`: design files, testbench,
    `filelist`, stimulus and expected-output files. `case_config.vh` sets
    the alpha switches.
  - `hardware/unit_tests/`: FIFO/L0/OFIFO and SFP unit tests used by the
    regression scripts.
  - `RESULTS.md` and `results/`: cycle ablation, mutation testing and
    regression records.
- **How to run**: `cd hardware/sim`, `iveri filelist`, `irun`. A successful
  run prints `Data matched`.
- **Result**: All regression cases match bit for bit. Work per layer run
  falls from 2,700 to 990 cycles (2.73×). The streaming corelet uses 9,466
  instead of 17,178 logic elements at 110.36 MHz.

## Added after the poster session

- [Weight-load overlap](WEIGHT_FILL_OVERLAP.md): 990 → 828 work cycles.
  Enable it with `-Pcore_tb.OVERLAP_WEIGHT_FILL=1`.
- [Zero-weight operand gating](WEIGHT_GATING.md): 12.8% fewer multiplier
  input toggles, 4.9% higher core dynamic power; off by default. Enable it
  with `-Pcore_tb.ZERO_WEIGHT_GATING=1`.
- [Standalone zero-skip scheduler](hardware/skip_ctrl/README.md): 421 logic
  elements and 125 registers at 159.16 MHz on the same FPGA.

`python -B measure_weight_fill_overlap.py` reruns the unit tests and all
regression cases in the four switch settings.
