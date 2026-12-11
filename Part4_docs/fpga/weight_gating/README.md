# Zero-weight operand gating on Cyclone IV GX

This post-poster experiment compares the streaming `corelet` with
`ZERO_WEIGHT_GATING` off and on. The frozen `features[27]` workload uses
85 zero weights out of 576. Each PE stores a nonzero-weight flag and masks
its local multiplier activation when its weight is zero. The activation
zero-word skip schedule is shared by both builds.

| Result | Gating off | Gating on | Change |
|---|---:|---:|---:|
| Sampled RTL multiplier-activation flips during execution, two jobs | 5,632 | 4,912 | −12.8% |
| Work cycles per job | 990 | 990 | 0 |
| Core dynamic thermal power | 71.57 mW | 75.11 mW | +3.54 mW (+4.95%) |
| Total thermal power | 237.79 mW | 241.33 mW | +3.54 mW (+1.49%) |
| I/O thermal power | 46.91 mW | 46.91 mW | 0.00 mW |
| Clock-control routing power | 39.09 mW | 41.40 mW | +2.31 mW |
| Logic elements | 9,470 | 9,871 | +401 (+4.23%) |
| Dedicated logic registers | 5,886 | 5,950 | +64 (+1.09%) |
| Slow-corner Fmax (1.20 V, 100 °C) | 109.89 MHz | 108.97 MHz | −0.92 MHz |

Both versions produce bit-exact outputs. The reduction in multiplier-input
activity comes with a higher estimated core dynamic power for this placement,
so the design keeps the gating parameter off by default. The
[RTL investigation](../../../Part3_Alphas/alpha1/WEIGHT_GATING.md) documents
how the flips were counted.

The [Quartus report extract](quartus_report_extract.txt) records the power,
activity coverage, fitter counts and slow-corner timing. The
[stimulus record](matched_stimulus.json) contains the matching input-port,
cycle-schedule and output hashes.

## Reproduce

Use Python 3.10 or later, Icarus Verilog with `iverilog` and `vvp` on PATH,
and Quartus Prime Lite 19.1.0 Build 670 with Cyclone IV support. The measured
RTL and input vectors come from commit `c73b1c9e5712a40211afb0caabfd8fb86dff7305`.
Run these commands from the repository root in PowerShell and adjust the
Quartus path to your installation.

```powershell
$env:QUARTUS_BIN = 'C:\intelFPGA_lite\19.1\quartus\bin64'
python -B Part4_docs/fpga/weight_gating/run_ab.py
python -B Part4_docs/fpga/weight_gating/postfit_ab.py
```

The first command checks both RTL runs against the golden output and fits the
two revisions with seed 1 and the same [199 physical input pins](matched_pins.qsf).
By default it uses the ignored `build/` directory beside the scripts. Set
`ECE284_AB_WORKDIR` to a fresh directory for a separate run. Generated reports
and waveforms require several GB of disk space.

The second command simulates each fitted Cyclone IV netlist at 100 MHz with
weight-load overlap disabled. It checks the post-fit results against the RTL
run, aligns fitted node names with the waveform, and imports each build's
zero-delay VCD into Quartus Power Analyzer for the same 13.160–25.770 µs
window. Each build's final `output_files/power_ab.pow.rpt` should list
`postfit/hier.vcd` and report High activity-source confidence. Resource counts
are in `power_ab.fit.summary`, and Fmax is in `power_ab.sta.rpt`.

These are power estimates for one workload and fitter seed. The fitted top
is `corelet`, with SRAM and testbench scheduling outside the fit. The
[Step 5 FPGA report](../../ECE284_Team_What_Can_IC_FPGA_Report.pdf) uses
the course's 20% input-toggle setting for its original comparison.
