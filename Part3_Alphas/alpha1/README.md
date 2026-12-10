# Streaming sparse dataflow

A 16-word streaming output FIFO overlaps calculation with write-back.
The testbench controller pipelines L0 and SFP operations, issues only
valid-window words, and skips all-zero words.

Run the [standalone hardware simulation](hardware/sim/README.md). The
trained sample passes bit-exactly. The baseline and the full schedule
take 2,700 and 990 work cycles. The [ablation and regression results](RESULTS.md)
record each contribution. The Quartus fit includes the streaming FIFO.
Bitmap generation, compact address selection and issue sequencing are
modeled in the testbench and lie outside that fit.

[Post-poster zero-weight gating experiment](WEIGHT_GATING.md) and
[weight-load/activation-fill overlap experiment](WEIGHT_FILL_OVERLAP.md).
