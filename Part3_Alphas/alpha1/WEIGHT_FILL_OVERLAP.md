# Overlapping the end of weight loading with activation fill

On the trained `features.27` fixture, the existing alpha takes **990 → 828 work
cycles per inference** (162 fewer, 16.4%). The weight-load stage takes **315 →
153 cycles** across the nine active kernel positions. Each active kernel
position loses exactly 18 idle controller cycles. The activation fill and
all later stage lengths stay the same.

| Input | Both off | Gating only | Overlap only | Both on |
| --- | ---: | ---: | ---: | ---: |
| Trained sample | 990 | 990 | 828 | 828 |
| One nonzero word with a 3×3 kernel | 695 | 695 | 533 | 533 |
| All zeros | 172 | 172 | 172 | 172 |

`load_pe_kernel` issues all eight weight reads before handing off to
`load_l0_activations`. Each L0 row has an independent FIFO. Delayed reads still
consume the queued weight words while the activation fill appends behind
them. Execution still starts after the activation fill. Its command
propagates through the array behind the weight-load command.

At each rising edge, the testbench checks all 64 PEs. If a PE receives
`inst_w[1]` (execute), its `load_ready_q` must already be clear. The PE clears
that flag on the edge that latches `b_q` for the current kernel position. An
execute on that same edge therefore fails the check. The regression also
suppresses the load command in a temporary copy to verify that the check
rejects an execute with no latched weight.

The schedule change lives in the testbench controller. Work cycles follow
the existing alpha accounting, excluding reset intervals between kernel
positions and standalone verification readback. The test covers simulation
cycles. The Quartus frequency and power figures describe the earlier build.

## Reproduction

With Python and Icarus Verilog on PATH, run from `Part3_Alphas/alpha1`.

```sh
python -B measure_weight_fill_overlap.py --output results/weight_fill_overlap.json
```

The runner first executes the bundled FIFO/L0/OFIFO and SFU unit tests from
the original Step 3 regression (commit `7efd489`). It then covers the eight
original layer cases plus a 3×3-kernel case with one nonzero activation word.
It runs two jobs per case in each of four
settings (both switches off, gating only, overlap only, and both on). The
testbench checks the issued partial sums, accumulated sums and ReLU
results. The runner compares final output files byte for byte, and checks
stage lengths, SRAM access counts and PE execution counts. With gating on,
the trained sample's multiplier-input bit flips at zero-weight PE execute
samples drop from 720 to 0 across two jobs, with or without overlap. The
[measured results](results/weight_fill_overlap.json) give cycle counts and
output hashes for both jobs.

To run only the bundled sample, run these commands from `Part3_Alphas/alpha1/hardware/sim`.

```sh
iverilog -g2012 -s core_tb -Pcore_tb.OVERLAP_WEIGHT_FILL=1 -Pcore_tb.ZERO_WEIGHT_GATING=1 -o sim.vvp -f filelist
vvp sim.vvp
```

Both switches default to off. The phase numbers and cycle counts are in
`cycles.csv`. In the trained case there are nine stage 2 entries per job,
each lasting 17 cycles with overlap and 35 without it.
