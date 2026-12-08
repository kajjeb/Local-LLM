"""
check_gpu.py: step 2 test. Does PyTorch see Eli's GPU, and can it train?

Run it inside the virtual environment (venv) from docs/step2-pytorch-rocm.md:
    python scripts/check_gpu.py

It does three things, each with a visible result:
  1. Detect: prints the PyTorch and ROCm versions and the GPU name and memory.
  2. Speed: multiplies two big matrices on the CPU and on the GPU and compares.
  3. Train: teaches a tiny network to fit a curve and prints the loss going down.

Note: on AMD, PyTorch still says "cuda" (NVIDIA's name). ROCm's HIP layer
answers the same calls, so torch.cuda.* talks to the Radeon card.
"""

import time

import torch


def detect():
    print("=== 1. Detect ===")
    print("PyTorch version :", torch.__version__)
    # torch.version.hip is set only in ROCm builds of PyTorch. None means a CPU or NVIDIA build.
    print("ROCm (HIP) build:", torch.version.hip)
    if not torch.cuda.is_available():
        print("GPU found       : NO. Check the driver, the render/video groups and the pip command.")
        return torch.device("cpu")
    props = torch.cuda.get_device_properties(0)
    print("GPU found       : yes")
    print("GPU name        :", props.name)
    print("GPU memory      : %.1f GB" % (props.total_memory / 1e9))
    # gcnArchName is the chip code, e.g. gfx1201 for the RX 9070 XT. Not every build has it.
    print("GPU chip        :", getattr(props, "gcnArchName", "n/a"))
    return torch.device("cuda")


def time_matmul(device, n=4096, repeats=10):
    """Multiply two n x n matrices `repeats` times. Returns TFLOPS (trillions of operations per second)."""
    a = torch.randn(n, n, device=device)
    b = torch.randn(n, n, device=device)
    a @ b  # warm-up: the first call loads GPU code, so we don't time it
    if device.type == "cuda":
        torch.cuda.synchronize()  # the GPU works in the background; wait until it is really done
    start = time.perf_counter()
    for _ in range(repeats):
        a @ b
    if device.type == "cuda":
        torch.cuda.synchronize()
    seconds = time.perf_counter() - start
    # One n x n matrix multiply is about 2*n^3 multiply-adds.
    return 2 * n**3 * repeats / seconds / 1e12


def speed(device):
    print("\n=== 2. Speed (4096 x 4096 matrix multiply, 32-bit floats) ===")
    cpu = time_matmul(torch.device("cpu"), repeats=3)
    print("CPU: %6.2f TFLOPS" % cpu)
    if device.type == "cuda":
        gpu = time_matmul(device)
        print("GPU: %6.2f TFLOPS  (%.0fx the CPU)" % (gpu, gpu / cpu))


def train(device):
    print("\n=== 3. Train a tiny network on %s ===" % device.type.upper())
    torch.manual_seed(0)  # same random start every run, like a fixed seed in NeuroEvo
    # Data: 1,000 points of y = sin(x). The network only sees the points, not the formula.
    x = torch.linspace(-3.14, 3.14, 1000, device=device).unsqueeze(1)
    y = torch.sin(x)
    # A 1-32-32-1 network: 1 input, two hidden layers of 32 neurons, 1 output (1,153 weights).
    net = torch.nn.Sequential(
        torch.nn.Linear(1, 32), torch.nn.Tanh(),
        torch.nn.Linear(32, 32), torch.nn.Tanh(),
        torch.nn.Linear(32, 1),
    ).to(device)
    # The optimizer changes the weights. Adam is the usual default.
    opt = torch.optim.Adam(net.parameters(), lr=0.01)
    for step in range(1, 1001):
        guess = net(x)
        # Loss = how wrong the guesses are (mean squared error). Lower is better.
        # It plays the role of NeuroEvo's fitness score, turned upside down.
        loss = torch.nn.functional.mse_loss(guess, y)
        opt.zero_grad()
        loss.backward()  # backpropagation: works out how each weight should move
        opt.step()       # moves every weight a small step in that direction
        if step in (1, 10, 100, 250, 500, 1000):
            print("step %4d   loss %.5f" % (step, loss.item()))
    print("Done if the loss fell from about 0.3 to below 0.001.")


if __name__ == "__main__":
    dev = detect()
    speed(dev)
    train(dev)
