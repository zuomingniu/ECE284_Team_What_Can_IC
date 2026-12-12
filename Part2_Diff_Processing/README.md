# Differential video processing

Python forms the three differences on the host. The RTL computes the
reference convolution in two nibble passes and reconstructs the other
three outputs in the SFP. Weights stay in the processing elements across
all passes and chunks at the same kernel position.

The conventional and differential methods take 8 and 5 passes per kernel
position, respectively. They took 225,736 and 146,129 work cycles on the
provided frames, with 8,192 exact output scalars per method. The work-cycle
counts exclude the 6,144 host subtractions. The testbench prints the pass
count of each method (`kernel_passes=72` and `kernel_passes=45` over nine
kernel positions) and ends with `PASS VIDEO`. With Icarus Verilog 11 the
full run takes about 40 minutes.

## Files in `sim/`

The stimulus and expected-output files use these names instead of the
suggested ones:

- `X0.txt` to `X3.txt`: the provided unsigned 8-bit frames.
- `weight_kij0.txt` to `weight_kij8.txt`: the weights W; `weight.mem` concatenates them for the testbench.
- `conv_input.mem`: high and low nibbles of all four frames (conventional method).
- `diff_input.mem`: high and low nibbles of X0, followed by ΔX1, ΔX2 and ΔX3 (differential method).
- `expected_frames.mem`: golden Y0 and reconstructed Y1 to Y3.
- `expected_raw_conv.mem`, `expected_raw_diff.mem`, `expected_pass_diff.mem`: per-kernel and per-pass partial sums.
- `video_config.vh`: frame size, kernel and chunk parameters.
- `prepare_vectors.py`: writes the files above from the frames and W, and records the per-frame error and ΔX statistics in `preparation.json`.

[Standalone simulation](sim/README.md) and [per-frame results](results/RESULTS.md).
