# Quantization-aware training

The [executed notebook](VGG16_Quantization_Aware_Training.ipynb) and its
[PDF](VGG16_Quantization_Aware_Training.pdf) record 90.94% CIFAR-10 test
accuracy with W4A4 and a maximum reconstruction error of 4.076e-6
for the selected sample. The 8-input, 8-output layer is `features[27]`.

Use this directory as the working directory when opening the notebook or running the commands below.
The checkpoint, training records and exported vectors are in [artifacts](artifacts/).

```sh
python -m pip install -r requirements.txt
python tools/check_handoff_vectors.py
python export_sim_vectors.py artifacts/vectors
```

To evaluate the supplied checkpoint and export a sample without retraining:

```sh
python train.py --device cuda --data-root data --output runs/reevaluate --evaluate artifacts/checkpoints/best.pth --sample-index 0
```
