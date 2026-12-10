# Post-poster experiment: zero-weight operand gating

The trained layer has 85 zero coefficients out of 576 (14.8%). Each
of the nine taps still has nonzero weights on every input and output
channel. The existing schedule therefore has no all-zero weight tap
or lane to skip on this workload.

With ZERO_WEIGHT_GATING=1, each PE latches a nonzero-weight bit
alongside the signed weight. It masks the local activation operand when
the weight is zero. The original activation still moves east, and the
partial-sum arithmetic and valid signal keep their original timing.
The flag resets with the weight register. The default is off. This
experiment uses the existing streaming, valid-window and activation
zero-word-skip schedule in both builds.

## A/B simulation

The table counts two identical jobs per build. All three cases match
the integer reference, including intermediate sums and final SRAM
readback. The schedule CSV and final outputs also match exactly
between builds.

| Fixed activations with these weights | Work cycles/job, off / on | Execute activation flips, off / on | Full-run activation flips, off / on |
|---|---:|---:|---:|
| Trained weights (85 zeros) | 990 / 990 | 5,632 / 4,912 | 17,852 / 15,614 |
| Dense signed control (0 zeros) | 990 / 990 | 5,632 / 5,632 | 22,024 / 22,024 |
| All-zero control (576 zeros) | 990 / 990 | 5,632 / 0 | 6,280 / 0 |

For the trained weights, gating removes 12.8% of the sampled execute
flips at the multiplier's activation input. All 720 removed
execute flips occur at zero-weight PEs. The full-run reduction is
12.5% at that input, or 10.1% with the unchanged weight-input flips
included. Activity on the east activation links stays the same.

The probe samples settled RTL signals on falling edges.
Execute counts require two consecutive valid samples with the same
resident weight. Full-run counts include loading and reset phases
and count transitions between known samples. These metrics are
switching proxies. They omit glitches, routing capacitance,
and the internal activity of the additional gating logic.


## Logic cost and equivalence

An eight-cycle Yosys SAT miter compared the two PE versions after an
initial reset. The east activation, south partial sum, and propagated
instruction matched for all input sequences within that bound.
The full-array Icarus tests separately exercise complete jobs.

| Array-only, generic 4-input LUT mapping | Gating off | Gating on |
|---|---:|---:|
| LUTs | 6,116 | 6,018 |
| Flip-flops | 1,497 | 1,561 |

The 64 extra flip-flops match the added weight flag per PE. The LUT
difference comes from this generic Boolean mapping and may change
with the FPGA fitter. For these numbers, read the four Verilog array
sources with Yosys 0.71, set ZERO_WEIGHT_GATING on mac_array, run
synth with -top mac_array -flatten -noabc, then run abc -lut 4
and stat for each value. See the [logic record](results/weight_gating_logic.json).
This flow supplies a register estimate and a LUT comparison. An
activity-driven Quartus timing and power run would be needed to
quantify any Cyclone IV gain.

## Reproduce

Run from alpha1 with Python and Icarus Verilog on PATH.

    python measure_weight_gating.py --output results/weight_gating.json

The [recorded results](results/weight_gating.json) include vector
hashes, checks per job and activity counts. Temporary simulation builds
are cleaned up automatically. For the hardware experiment, set
ZERO_WEIGHT_GATING on the alpha1 corelet. The published Quartus
measurements for the streaming FIFO use the original revision.
