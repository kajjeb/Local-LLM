# Level 3, part B: a small GPT trained on TinyStories, sized for Eli's 16 GB RX 9070 XT.
# Run from the nanoGPT folder:
#   python train.py ~/Local-LLM/configs/train_tinystories_eli.py
# Any setting can be changed on the command line, e.g. --max_iters=100

out_dir = 'out-tinystories'
dataset = 'tinystories'        # reads data/tinystories/train.bin and val.bin

# how often to check progress and save
eval_interval = 500            # measure train/val loss every 500 steps, save a checkpoint
eval_iters = 100               # batches averaged for each measurement
log_interval = 10              # print one line every 10 steps
always_save_checkpoint = True  # lots of data, so no overfitting worry: always save

wandb_log = False              # wandb is an online service with an account: keep it off

# data per step: 32 stories-chunks x 512 tokens x 4 = 65,536 tokens per step
batch_size = 32
block_size = 512               # the model sees up to 512 tokens (about 2 short stories)
gradient_accumulation_steps = 4

# the model: about 51M parameters (25.7M of them are the token table for GPT-2's 50,304 tokens)
n_layer = 8
n_head = 8
n_embd = 512
dropout = 0.0                  # no dropout needed with this much data
bias = False

# learning rate schedule: warm up, then slowly lower
learning_rate = 1e-3
max_iters = 10000              # 10,000 x 65,536 = about 655M tokens, a bit more than one pass over the data
lr_decay_iters = 10000
min_lr = 1e-4
warmup_iters = 500
beta2 = 0.95
weight_decay = 0.1
