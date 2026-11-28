We train on the SST-2 dataset with a 80/10/10 train/dev/test split. The model is a PyTorch Transformers encoder trained on 8 GPUs for 10 epochs with batch size 32 and learning rate 2e-05, warmup 500 steps and dropout 0.1. We set the random seed to 42 and run the script train.py. We report accuracy averaged over 3 runs. A limitation is that throughput degrades when sequences exceed 512 tokens.

