# Quantization-aware training

The [executed notebook](VGG16_Quantization_Aware_Training.ipynb) and its [PDF](VGG16_Quantization_Aware_Training.pdf) show the recorded W4A4 run. The [Step 1 handoff](../../HANDOFF.md) describes the software, dependencies and frozen data in the checkout root. To rerun the notebook, use the repository root as the working directory. To refresh the canonical vanilla text files from the frozen training output:

```sh
python Part1_Vanilla/software/export_sim_vectors.py artifacts/vectors
```
