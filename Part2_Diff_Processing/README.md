# Differential video processing

Python forms the three differences on the host. The RTL computes the
reference convolution in two nibble passes and reconstructs the other
three outputs in the SFP. Weights stay in the processing elements across
all passes and chunks at the same kernel position.

The conventional and differential methods take 8 and 5 passes per kernel
position, respectively. They took 225,736 and 146,129 work cycles on the
provided frames, with 8,192 exact output scalars per method. The work-cycle
counts exclude the 6,144 host subtractions.

[Standalone simulation](sim/README.md) and [per-frame results](../Part2/results/RESULTS.md).
