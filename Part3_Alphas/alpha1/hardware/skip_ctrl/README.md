# Zero-word skip scheduler

This standalone RTL implements the issue schedule in alpha1/hardware/verilog/core_tb.v at f15945c. The fixture uses a 6x6 padded input, a 3x3 kernel, stride 1 and a 4x4 output.

The host packs nonzero words and supplies the bitmap. The SRAM reader asserts bitmap_we on each returned 32-bit word, least significant word first. Two words cover the frozen sample's 36 occupancy bits. After all words have been loaded, the caller pulses start for a legal tap (0 through K*K-1), then waits for done before starting another tap or writing a new bitmap.

The controller decodes the tap and forms the pending window mask. A lowest-set-bit selector emits positions in row-major order, and a pipelined row-wise population count calculates the number of occupied input positions before each issued position. This is the packed L1 address. The destination is tap*NOUT + output_index. The first issue appears three clocks after start. Subsequent issues are consecutive at one per clock; done coincides with the final issue. An empty tap produces done and tap_empty together with no issue, three clocks after start.

## FPGA result

Quartus Prime Lite 19.1.0 Build 670 Patch 0.02std, Cyclone IV GX EP4CGX150DF31I7AD, seed 1, 10 ns clock constraint and all ports virtual.

| Metric | Standalone scheduler | Streaming corelet | Scheduler / corelet |
|---|---:|---:|---:|
| Logic elements | 421 | 9,466 | 4.45% |
| Dedicated logic registers | 125 | 5,886 | 2.12% |
| Fmax, Slow 1200 mV 100 C | 159.16 MHz | 110.36 MHz | |
| Setup / hold slack at 100 MHz, Slow 100 C | +3.717 / +0.396 ns | +0.939 / +0.395 ns | |

The fitted scheduler has 57 virtual pins, zero physical user pins and zero embedded memory bits. The area covers the bitmap receiver, tap window selector, rank calculation and issue sequencing. The original host-side nonzero detection and compaction, SRAM movement, weight-load coordination, downstream backpressure and psum scatter storage remain outside the fit. The ratios compare isolated blocks. The standalone fit does not establish combined Fmax, integrated cycle savings, or revised energy for the streaming design. Larger and rectangular parameter sets were tested in simulation; only the 6x6 case was fitted.

## Verify and reproduce

From this directory at Part3_Alphas/alpha1/hardware/skip_ctrl in the repository:

    python prepare_skip_vectors.py
    iverilog -g2012 -s skip_ctrl_tb -o skip_tb.vvp skip_ctrl.v skip_ctrl_tb.v
    vvp skip_tb.vvp
    quartus_sh --flow compile skip_ctrl -c skip_ctrl

The Python model walks each tap window and generates compact addresses and psum destinations independent of the controller's priority selector and popcount implementation. The testbench compares every pair and checks that valid outputs arrive without bubbles.

| Case | Issues | Empty taps |
|---|---:|---:|
| Frozen input | 100 | 0 |
| All zero | 0 | 9 |
| Seeded sparse input | 39 | 0 |
| All occupied | 144 | 0 |

The frozen case issued 9, 12, 9, 12, 16, 12, 9, 12, 9 words in tap order. The same scoreboard also passed for padded 18x18 with K=3, rectangular 5x8 with K=2 and 1x1 with K=1. To reproduce another size, pass the dimensions and kernel to prepare_skip_vectors.py and set matching H, W and K parameters on skip_ctrl_tb with Icarus's -P options.

See [Quartus extract](quartus_report_extract.txt) and [simulation extract](simulation_extract.txt).
