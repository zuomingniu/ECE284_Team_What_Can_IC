Run from this directory.

```sh
iveri filelist
irun
```

With stock Icarus Verilog, use `iverilog -g2012 -s core_tb -o sim.vvp -f filelist`
followed by `vvp sim.vvp`. A successful run prints `Data matched`.

- `activation.txt` holds 36 row-major words for a padded 6 × 6 input.
- `weight_kij0.txt` to `weight_kij8.txt` each contain eight output-channel words, one file per row-major kernel position.
- `psum.txt` holds 16 row-major output words with eight signed 16-bit lanes per word.

Activations are unsigned 4-bit. Weights are signed 4-bit. In each word,
channel zero occupies the least-significant lane. The bundled golden is
post-ReLU. The testbench also accepts a complete pre-ReLU accumulated
golden in the same packing. The intermediate integer reference is
computed from the input files at runtime and the supplied golden is
required to match in one domain. Plain binary rows and HW7 comment
headers starting with # or / are accepted.
