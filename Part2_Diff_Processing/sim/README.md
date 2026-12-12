Run `iveri filelist` and then `irun` from this directory. With stock
Icarus Verilog, run `iverilog -g2012 -s core_tb -o sim.vvp -f filelist`
followed by `vvp sim.vvp`. A successful run prints `PASS VIDEO`; with
Icarus Verilog 11 it takes about 40 minutes.
The [recorded teacher-frame run](../results/RESULTS.md) used Icarus Verilog
11.0 and covered both methods on all four 16×16 frames.

The bundled stimuli and integer references are ready to use. To regenerate
them from the four unsigned CHW frames and the per-kernel weights, run
`python prepare_vectors.py`. The parameters and weight provenance are
recorded in `case.json` and `weights_metadata.json`.

- `conv_input.mem` holds both nibbles of all four frames.
- `diff_input.mem` holds both nibbles of X0 followed by three signed 4-bit deltas.
- `weight.mem` concatenates the nine files `weight_kij0.txt` to `weight_kij8.txt`.
- `expected_raw_*.mem`, `expected_pass_diff.mem` and `expected_frames.mem` check kernel partials, pass sums and the four final frames.
