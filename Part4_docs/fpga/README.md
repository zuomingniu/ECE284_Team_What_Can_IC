# Step 5: corelet on Cyclone IV GX

**Status: done.** Full compilation and power analysis completed with Quartus Prime 19.1 Lite for two revisions: the baseline corelet and the Step 6 alpha corelet (streaming output FIFO). Detailed numbers, settings and notes are in [RESULTS.md](RESULTS.md).

The [post-poster weight-gating experiment](weight_gating/) uses separate post-fit
waveforms for the gating-off and gating-on versions of the streaming corelet.

| Result | Baseline (`vanilla_corelet`) | Alpha (`alpha_corelet`) |
|---|---:|---:|
| Device | Cyclone IV GX EP4CGX150DF31I7AD | same |
| Top-level entity | `corelet` (8x8 array, 4-bit activation/weight, 16-bit psum; SRAM excluded) | same, `STREAM_OFIFO=1` |
| **Fmax, slow corner (Slow 1200mV 100C)** | **111.82 MHz** | **110.36 MHz** |
| **Total power (100 MHz clock, 20% input toggle rate)** | **395.47 mW** | **315.22 mW** |
| Logic elements | 17,178 / 149,760 (11%) | 9,466 / 149,760 (6%) |
| Registers | 12,098 | 5,886 |
| Energy per inference (`features[27]`) | 10.68 µJ (2,700 cycles) | 3.12 µJ (990 cycles) |

Screenshots: baseline [Fmax](fmax_slow_100C_baseline_v2.png) and [power](power_summary_baseline_v2.png); alpha [Fmax](fmax_slow_100C_alpha.png) and [power](power_summary_alpha.png). `fmax_slow_100C.png` and `power_summary.png` are from the first run (2026-11-26, before the Step 6 FIFO fix: 112.97 MHz, 373.79 mW).

## Files

| File | Role |
|---|---|
| `vanilla_corelet.qpf` | Quartus project; lists both revisions |
| `vanilla_corelet.qsf` | Baseline settings (device, sources, 20% input toggle rate, virtual pins) |
| `alpha_corelet.qsf` | Same settings plus `set_parameter -name STREAM_OFIFO 1` |
| `vanilla_corelet.sdc` | 10 ns (100 MHz) clock constraint on `clk`, used by both revisions |
| `fpga_src/` | Quartus-compatible copies of 5 Step 2 files (see below) |
| `RESULTS.md` | Final timing, power, resource and energy results for both revisions |

The remaining source files, including `ofifo_stream.v` and the fixed `fifo_depth64.v`, are read directly from [the vanilla Verilog directory](../../Part1_Vanilla/hardware/verilog/).

## Differences from the Step 2 simulation sources

1. Quartus rejects module-level `for` loops without `generate`/`endgenerate` (error 10170), although Vivado accepts them. `fpga_src/` holds copies of `mac_row.v`, `mac_array.v`, `l0.v`, `ofifo.v` and `fifo_mux_2_1.v` with only those two keywords added. These copies preserve the logic in the vanilla simulation sources.
2. `corelet` has 588 ports, but the F896 package has only 475 user I/O. All outputs are assigned as virtual pins. Inputs stay real pins so the 20% input toggle rate applies to them. Output-driver power is therefore not included in the I/O power.

## Reproduce

1. Open `vanilla_corelet.qpf` in Quartus Prime 19.1 Lite with Cyclone IV device support installed.
2. Select the revision in the toolbar: `vanilla_corelet` for the baseline, `alpha_corelet` for the alpha.
3. Processing → Start Compilation.
4. For the alpha, confirm the parameter took effect: the Analysis & Synthesis hierarchy should contain `ofifo_stream:stream_output.output_buffer`.
5. Compilation Report → Timing Analyzer → Slow 1200mV 100C Model → Fmax Summary. The Slow 1200mV −40C model gives 127.50 MHz (baseline) and 126.17 MHz (alpha), so the 100C model is the limiting slow corner.
6. Processing → Power Analyzer Tool → Start. No input activity files are used; input I/O toggle rate is 20% and internal nodes use vectorless estimation. Quartus reports confidence "Low" because no simulation activity is supplied.

Compilation outputs (`db/`, `incremental_db/`, `output_files/`, `*.rpt`) are git-ignored.
