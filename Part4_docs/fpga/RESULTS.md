# Step 5 results: corelet on Cyclone IV GX

Run on 2026-11-28 with Quartus Prime 19.1.0 Build 670 Patches 0.02std SJ Lite Edition, on branch `alpha/l0-pipeline`. Both revisions completed full compilation (Analysis & Synthesis, Fitter, Assembler, Timing Analyzer) and Power Analyzer with identical settings.

| Revision | What it builds |
|---|---|
| `vanilla_corelet` | Baseline corelet with the course 64-word OFIFO; includes the Step 6 `fifo_depth64` write-while-full fix |
| `alpha_corelet` | Same sources and settings plus `set_parameter -name STREAM_OFIFO 1`: the 16-word streaming OFIFO (`ofifo_stream.v`) used by the Step 6 alpha |

The Analysis & Synthesis hierarchy confirms the alpha revision instantiates `ofifo_stream:stream_output.output_buffer`.

## Final numbers

| Metric | Baseline | Alpha | Change |
|---|---:|---:|---:|
| **Fmax, slow corner (Slow 1200mV 100C)** | **111.82 MHz** | **110.36 MHz** | −1.3% |
| Fmax, Slow 1200mV −40C | 127.50 MHz | 126.17 MHz | −1.0% |
| **Total thermal power (100 MHz, 20% input toggle rate)** | **395.47 mW** | **315.22 mW** | −20.3% |
| Core dynamic | 218.67 mW | 138.55 mW | −36.6% |
| Core static | 119.81 mW | 119.38 mW | −0.4% |
| I/O | 56.99 mW | 57.29 mW | +0.5% |
| Logic elements | 17,178 / 149,760 (11%) | 9,466 / 149,760 (6%) | −44.9% |
| Combinational functions | 12,093 | 7,524 | −37.8% |
| Dedicated logic registers | 12,098 | 5,886 | −51.3% |
| Memory bits / 9-bit multipliers / PLLs | 0 / 0 / 0 | 0 / 0 / 0 | — |
| Pins | 199 real + 389 virtual | 199 real + 389 virtual | — |

The register saving comes from the output FIFO: the course OFIFO holds 8 × 64 × 16 = 8,192 data bits, the streaming FIFO 8 × 16 × 16 = 2,048. Its asynchronous read cannot use M9K blocks, so it is built from registers and memory bits stay at 0.

## Timing (10.000 ns / 100 MHz constraint on `clk`)

| Model | Baseline setup / hold slack | Alpha setup / hold slack |
|---|---|---|
| Slow 1200mV 100C (limiting) | +1.057 ns / +0.395 ns | +0.939 ns / +0.395 ns |
| Slow 1200mV −40C | +2.157 ns / +0.325 ns | +2.074 ns / +0.325 ns |
| Fast 1200mV −40C | +5.874 ns / +0.167 ns | +5.747 ns / +0.167 ns |

Both revisions meet 100 MHz in all corners. Fmax is internal register-to-register timing. In both revisions the critical path starts at an activation register of the last MAC row (`row_num[8]`), runs through the multiply-accumulate chain and ends at an output FIFO data register; it is the same path, so Fmax changes only by placement. External input/output delays are not specified, so input ports are reported as unconstrained; no false paths were added.

## Power (Power Analyzer)

| Block type | Baseline | Alpha |
|---|---:|---:|
| Register cells | 86.32 mW | 54.38 mW |
| Clock control | 63.38 mW | 44.48 mW |
| Combinational cells | 59.97 mW | 30.02 mW |
| I/O | 58.45 mW | 59.42 mW |

Settings, identical in both revisions: clock 100 MHz from the SDC; default input I/O toggle rate 20%; no VCD/SAF input files; vectorless estimation for internal nodes (default toggle rate 12.5%); ambient 25 °C, auto-computed junction temperature 27.1 °C (baseline) and 26.7 °C (alpha); preset cooling "23 mm heat sink with 200 LFPM airflow"; board thermal model None (conservative). Confidence is "Low" because no simulation activity is supplied, as expected for a vectorless estimate.

Most of the dynamic saving is fewer registers: less register power, a smaller clock tree and less routing. Because the estimate is vectorless, it does not see the lower switching activity of the alpha dataflow (zero-word skipping, fewer SRAM accesses); a gate-level VCD would be needed for that.

## Energy per inference (`features[27]`, sample 0)

E = P × N / f with f = 100 MHz and N from Step 6 (work cycles):

| | Cycles | Power | Energy |
|---|---:|---:|---:|
| Baseline | 2,700 | 395.47 mW | 10.68 µJ |
| Alpha | 990 | 315.22 mW | 3.12 µJ |
| Ratio | 2.73× | 1.25× | **3.42×** |

Counting core dynamic power only: 5.90 µJ → 1.37 µJ. Both power figures are vectorless estimates at the same settings, and the corelet excludes the SRAM, so SRAM access energy is not included.

## Comparison with the first Step 5 run (2026-11-26)

| Metric | First run (before FIFO fix) | Baseline refit |
|---|---:|---:|
| Fmax, Slow 100C | 112.97 MHz | 111.82 MHz |
| Total power | 373.79 mW | 395.47 mW |
| Core dynamic / static / I/O | 211.54 / 119.73 / 42.52 mW | 218.67 / 119.81 / 56.99 mW |
| Logic elements | 17,169 | 17,178 |
| Registers | 12,098 | 12,098 |

The only RTL difference is the one-line `fifo_depth64` fix (`!full` added to the write enable). Logic grows by 9 LEs and register count is unchanged. Most of the 21.7 mW total difference is I/O power, with the same power settings in both runs; it reflects the new fit, not the FIFO change. The refit numbers above are the ones to compare with the alpha, since both use the same sources and the same compilation.

## Changes needed for Quartus

1. **`generate` blocks.** Quartus rejects module-level `for` loops without `generate`/`endgenerate` (error 10170), which Vivado accepts. Patched copies of `mac_row.v`, `mac_array.v`, `l0.v`, `ofifo.v` and `fifo_mux_2_1.v` are in `fpga_src/`. Each copy only adds the two keywords around the existing loop. The simulation uses the vanilla HDL. `ofifo_stream.v` already uses `generate` and is shared by both flows.
2. **Virtual pins.** `corelet` has 588 ports, but the F896 package has 475 user I/O. All outputs (`ofifo_out`, `sfp_out`, `pmem_write_data` and the five status bits) are assigned `VIRTUAL_PIN ON`. Inputs remain real pins so the 20% input toggle rate applies to them. Output-driver power is therefore not included in the I/O power.
3. Some `inst` bits (SRAM control/address fields that `corelet` does not use) have no clock domain; Power Analyzer assumes 0 toggle rate for them. They drive no logic in `corelet`.

Raw reports (`output_files/*.rpt`) are git-ignored; force-add them if the grader needs them.
