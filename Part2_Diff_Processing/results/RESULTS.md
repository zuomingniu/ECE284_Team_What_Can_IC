# Part 2 results: teacher frames

**Both methods reproduce all 8,192 raw convolution outputs of the four frames exactly. The differential method runs 5 instead of 8 passes per kernel position and takes 146,129 instead of 225,736 work cycles (35.3% fewer, 1.545× faster).**

Simulated with Icarus Verilog 11.0 at commit `11500a6`; inputs are the four unsigned 8-bit frames of the 2026-11-23 course update (8 × 16 × 16 each) and W is the trained Part 1 layer `features[27]`.

## Error against the 8-bit reference

The reference Y<sub>i</sub> is the direct integer convolution of the 8-bit frame X<sub>i</sub> with W, computed independently in Python. Errors compare the outputs the RTL wrote to the psum SRAM.

| Frame | Conventional mismatches | Max error | MSE | Differential mismatches | Max error | MSE | Output range |
|---|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 / 2,048 | 0 | 0 | 0 / 2,048 | 0 | 0 | -11,199 to 6,713 |
| 1 | 0 / 2,048 | 0 | 0 | 0 / 2,048 | 0 | 0 | -11,241 to 6,707 |
| 2 | 0 / 2,048 | 0 | 0 | 0 / 2,048 | 0 | 0 | -11,196 to 6,663 |
| 3 | 0 / 2,048 | 0 | 0 | 0 / 2,048 | 0 | 0 | -11,227 to 6,709 |

With zero error the SQNR is unbounded for both methods.

## Differential inputs ΔX<sub>i</sub> = X<sub>i</sub> − X<sub>0</sub>

| Delta | Min | Max | Zeros | Equal to +7 | Equal to −8 | Outside [−8, 7] |
|---|---:|---:|---:|---:|---:|---:|
| X1 − X0 | -7 | 7 | 453 (22.1%) | 30 | 0 | 0 |
| X2 − X0 | -7 | 7 | 473 (23.1%) | 28 | 0 | 0 |
| X3 − X0 | -7 | 7 | 487 (23.8%) | 27 | 0 | 0 |

Every delta fits signed 4 bits, so no value saturates and the differential result is exact. The deltas are formed on the host: 6,144 subtractions, together with nibble splitting and file I/O, are outside the RTL cycle count. Per kernel position the differential method streams 5,120 input bytes instead of 8,192.

## Work

| Method | Passes per kernel position | Passes per layer | Tile executions | Work cycles |
|---|---:|---:|---:|---:|
| Conventional | 8 | 72 | 288 | 225,736 |
| Differential | 5 | 45 | 180 | 146,129 |

W is loaded once per kernel position (9 loads per method) and stays in the PEs for all passes and spatial chunks. Work cycles count every stage below 90 (resets, loads, gathers, compute, write-back and reconstruction); stage 90 is verification and is excluded.

## Files

| File | Contents |
|---|---|
| [teacher_updated/summary.json](teacher_updated/summary.json) | Full record: configuration, input hashes, per-frame errors, delta statistics, per-kernel load and cycle records, source hashes |
| `teacher_updated/conventional_frame0..3.txt`, `differential_frame0..3.txt` | Outputs read back from the psum SRAM |
| [teacher_updated/simulation.log](teacher_updated/simulation.log) | Simulator log ending in `PASS VIDEO` |
| [cycle_comparison.png](cycle_comparison.png) | Work-cycle comparison figure |

Reproduce the bundled case with the [standalone testbench](../sim/README.md). The [development runner](https://github.com/ViolinConcerto/ECE284_what_can_ic/tree/c9ea3a0e018e7ac6a3d4b5c8955305a62c124aa7/Part2) also runs the synthetic regression cases.
