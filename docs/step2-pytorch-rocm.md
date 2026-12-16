# Step 2: PyTorch on ROCm on Eli's Ubuntu

Goal: PyTorch (the training library) uses the RX 9070 XT under Ubuntu, and `scripts/check_gpu.py` shows a training loss going down on the GPU. Levels 3 and 4 here, and NeuroEvo project 3, all train on this setup.

Checked against AMD's documentation on 2026-12-08: the current release is **ROCm 10.2.0**, which lists the RX 9070 XT (chip code `gfx1201`) as supported, with **PyTorch 2.15.0**.

Words in **bold** the first time are in [glossary.md](glossary.md).

## 0. Before you start
Ubuntu isn't on Eli yet? Install it first with [ubuntu-dual-boot.md](ubuntu-dual-boot.md) (Ubuntu 26.04.1 LTS, on the spare Samsung SSD).

In the BIOS, turn on **Above 4G Decoding** and **Resizable BAR** (called Smart Access Memory on some AMD boards). Most RX 9070 XT setups already have them on.

## 1. Check Ubuntu and the kernel
```bash
lsb_release -d     # Ubuntu version
uname -r           # Linux kernel version
```
ROCm 10.2 supports the RX 9070 XT on:
- Ubuntu **26.04.1** (its normal kernel, 7.0), or
- Ubuntu **24.04.5** with the **HWE** kernel 7.0. If `uname -r` shows 6.x, install it: `sudo apt install --install-recommends linux-generic-hwe-24.04`, then reboot.
- (22.04.5 also works with HWE 6.8, but is older. Upgrade if you're on it.)

Send me the two lines if you're not sure.

## 2. Install AMD's GPU kernel driver (amdgpu)
The **kernel driver** is the part of Linux that talks to the card. Ubuntu already includes one, but AMD's page asks for their own version (31.60 or 31.70) for ROCm on Radeon.

Ubuntu 24.04:
```bash
sudo apt update
wget https://repo.radeon.com/amdgpu-install/31.70/ubuntu/noble/amdgpu-install_31.70.317000-1_all.deb
sudo apt install ./amdgpu-install_31.70.317000-1_all.deb
sudo apt update
sudo apt install amdgpu-dkms
```
Ubuntu 26.04 (codename `resolute`): same file name, but from the `resolute` folder. Do not use the `noble` one on 26.04.
```bash
sudo apt update
wget https://repo.radeon.com/amdgpu-install/31.70/ubuntu/resolute/amdgpu-install_31.70.317000-1_all.deb
sudo apt install ./amdgpu-install_31.70.317000-1_all.deb
sudo apt update
sudo apt install amdgpu-dkms
```
Check your codename with `lsb_release -cs` (`noble` = 24.04, `resolute` = 26.04). If you installed the wrong one by mistake, run `sudo apt purge amdgpu-dkms amdgpu-install` and `sudo apt autoremove` first, then use the right file.

**Secure Boot:** `amdgpu-dkms` builds the driver on your PC, so with Secure Boot on, Ubuntu asks you to set a one-time password during the install. After the next reboot a blue **Perform MOK management** screen appears. Choose **Enroll MOK**, then **Continue**, then **Yes**, type that password, then **Reboot**. Secure Boot stays on and Windows is not affected. If you missed it, run `sudo mokutil --import /var/lib/dkms/mok.pub`, set a password, and reboot.

Check the driver loaded: `lsmod | grep amdgpu` should list `amdgpu`, `amdttm` and `amdkcl` (the last two are AMD's DKMS build).

`amdgpu-dkms` is the usual package name in AMD's driver guide, but the ROCm 10.2 page only links to that guide without spelling the command out. If apt says the package doesn't exist, stop and send me the message.

If an older ROCm (7.2.4 or earlier) is installed, AMD says to remove it first. Check with `apt list --installed | grep -i rocm`.

## 3. Give your user access to the GPU
```bash
sudo usermod -a -G render,video $LOGNAME
sudo reboot
```
After the reboot, `groups` should list `render` and `video`.

## 4. Make a Python virtual environment and install PyTorch
A **venv** is a private folder of Python packages for one project, so nothing touches the system Python.
```bash
sudo apt install python3.14 python3.14-venv libatomic1 libquadmath0 git   # 26.04. On 24.04 use python3.12 and python3.12-venv
git clone https://github.com/kajjeb/Local-LLM.git ~/Local-LLM
cd ~/Local-LLM
python3.14 -m venv .venv                # 24.04: python3.12
source .venv/bin/activate          # the prompt now starts with (.venv)
python -m pip install --upgrade pip
python -m pip install --index-url https://stable.repo.amd.com/rocm/whl-next/ \
    "torch[device-gfx1201]==2.15.0+rocm10.2.0" \
    "torchvision[device-gfx1201]==0.29.2+rocm10.2.0" \
    "torchaudio==2.11.1+rocm10.2.0"
python -m pip install numpy
```
If pip says "no matching distribution", the wheels may not be built for your Python version yet. Install Python 3.12 next to the system one with `uv` (an official tool for managing Python versions: `curl -LsSf https://astral.sh/uv/install.sh | sh`, then `uv venv --python 3.12 .venv`) and rerun the install.

This is AMD's own **pip** command for the RX 9070 XT. The `[device-gfx1201]` part fetches the ROCm libraries built for your chip as Python **wheels**, so you don't need AMD's separate `apt install rocm` packages for PyTorch. The download is a few GB.

Each new terminal: `cd ~/Local-LLM && source .venv/bin/activate`.

## 5. Test it
```bash
python scripts/check_gpu.py
```
What you should see:
1. **Detect**: `ROCm (HIP) build` shows a version, `GPU found: yes`, the name `AMD Radeon RX 9070 XT`, about 16 GB, chip `gfx1201`.
2. **Speed**: the GPU many times faster than the CPU.
3. **Train**: the loss falls from about 0.3 to below 0.001.

Step 2 is done when all three work. Paste the output in the project thread and I'll record your numbers here.

## If something goes wrong
- `GPU found: NO` and `ROCm (HIP) build: None`: pip installed a non-ROCm PyTorch. Rerun the install command in step 4 inside the venv.
- `GPU found: NO` with a HIP version shown: usually the groups (step 3) or the driver (step 2). Send me the output of `groups` and `dmesg | grep -i amdgpu | tail -20`.
- Anything else: paste the full error message.

## Sources
- [Install PyTorch for ROCm (AMD)](https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/frameworks/pytorch/install.html)
- [Install AMD ROCm 10.2.0](https://rocm.docs.amd.com/en/latest/install/rocm.html)
- [ROCm 10.2.0 compatibility matrix](https://rocm.docs.amd.com/en/docs-10.2.0/compatibility/compatibility-matrix.html)

## Results
Run on 2026-12-15:
- Ubuntu 26.04.1 LTS, kernel 7.0.0-48-generic, Python 3.14 venv
- PyTorch 2.15.0+rocm10.2.0, HIP build 7.17.26434
- GPU: AMD Radeon RX 9070 XT (`gfx1201`), 17.1 GB reported
- Matrix multiply (4096 x 4096, 32-bit): GPU 16.62 TFLOPS, CPU 1.04 TFLOPS (16x)
- Training loss: 0.27825 at step 1, 0.00040 at step 100, 0.00000 at step 500
