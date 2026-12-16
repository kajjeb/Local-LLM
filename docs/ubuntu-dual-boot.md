# Install Ubuntu next to Windows on Eli (dual boot)

Goal: Eli starts Windows exactly as before for everyone, and Karl can choose to start **Ubuntu 26.04.1 LTS** instead. Ubuntu goes on Eli's **spare Samsung 250 GB SATA SSD** (the empty drive that was F:), so no Windows drive is touched. Step 2 ([step2-pytorch-rocm.md](step2-pytorch-rocm.md)) runs on this Ubuntu.

Rule for this guide: **almost no effect on the Windows install.** Eli is shared, so nothing here touches C: or D:, turns off Secure Boot, changes Fast Startup, or makes other people see a new menu at boot.

Checked against Ubuntu's and AMD's pages on 2026-12-16. Words in **bold** the first time are in [glossary.md](glossary.md). Windows on Eli is in French, so French menu names are given in brackets.

## Eli's drives (checked 2026-12-15)

| Windows disk # | Drive | Connection | Size | Letter | Use |
| --- | --- | --- | --- | --- | --- |
| 3 | WD_BLACK SN850X | NVMe | 2 TB | C: | Windows, and Windows' **ESP** (100 MB). **Don't touch.** |
| 2 | TEAM TM8FPK002T | NVMe | 2 TB | D: "Data" | Shared data. Don't touch. |
| 0 | WD WDS100T2B0A | SATA | 1 TB | E: "DATA SATA" | Data. Don't touch. |
| **1** | **Samsung SSD 850 EVO** | **SATA** | **250 GB** | **F: "SSD SATA"** | **Spare and empty. Ubuntu goes here.** |
| 4, 5 | WD My Passport | USB | 1 TB, 4 TB | H:, I: | Unplug both during the install. |

Also checked: **UEFI** firmware, **Secure Boot** on, **BitLocker** off on every drive. Motherboard: ASRock B650M Pro RS WiFi (boot menu key **F11**, BIOS setup **F2** or **Del**).

Windows disk numbers can change between restarts, so always recognise the Samsung by its **name and its 250 GB size**. It's the only drive that small.

## Which Ubuntu
**Ubuntu 26.04.1 LTS** (desktop, amd64), released August 2026. Its normal **kernel** 7.0 is what ROCm 10.2 needs for the RX 9070 XT, so step 2's HWE-kernel detour isn't needed. AMD's driver folder has a `resolute` (26.04) version, which step 2 uses.

## How it works, in one paragraph
A PC with **UEFI** firmware (the modern BIOS) starts by reading a small **EFI system partition (ESP)** on a disk. In it, each OS keeps its **bootloader**: Windows has *Windows Boot Manager*, Ubuntu has **GRUB**. The firmware keeps a list of these bootloaders and a **boot order**; the first one in the list starts by itself. A **boot menu key** (F11 on Eli) shows the list once, so you can pick another without changing the order.

So "dual boot" means: put Ubuntu's partitions and bootloader somewhere, and decide how you pick between them.

## The options, from least to most effect on Windows

| # | Where Ubuntu goes | Its bootloader | How you pick Ubuntu | What changes for Windows and other users |
| --- | --- | --- | --- | --- |
| **A** ✅ | A spare drive, all of it | Its own ESP on that drive | Boot menu key | Nothing on the Windows drives. **Chosen for Eli: the spare Samsung SSD.** |
| B | Space shrunk from D: | Its own ESP on D:'s drive | Boot menu key | D: gets smaller. C: and Windows' ESP untouched. Kept below as a fallback. |
| C | Space shrunk from a partition on C:'s drive | Shared: added to Windows' ESP | Boot menu key | An `ubuntu` folder inside Windows' ESP. Not needed on Eli. |
| D | Any of the above | Any | GRUB menu at every start, Windows chosen after 5 s | Everyone sees a menu at every start. **Not recommended on a shared PC.** |

Why A on Eli: the Samsung is empty and spare, so nothing is resized and Ubuntu keeps its own bootloader on its own drive. It's a SATA SSD (about 550 MB/s, against ~7000 MB/s for the NVMe drives): Ubuntu and model loading are a bit slower, but training speed depends on the GPU, not the disk. 250 GB is enough for Ubuntu, PyTorch and the Level 3 and 4 datasets; keep an eye on space with `df -h`.

Not covered on purpose:
- **"Erase disk and install Ubuntu"** in the installer. It wipes a whole drive and it's too easy to pick the wrong one. We wipe the Samsung in Windows instead, where you can see its name.
- WSL (Linux inside Windows). It isn't dual boot.

What option A still changes, honestly:
- F: disappears from Windows (it was empty).
- The motherboard's boot list gains an "ubuntu" entry. The installer may put it first; step 8 puts Windows back first.
- Windows' clock: Ubuntu and Windows read the hardware clock differently. Without step 9, Windows would show the wrong time (5 hours off) after Karl uses Ubuntu.

---

## 1. Check the drives in Windows (done 2026-12-15)
The results are in the table above. To check again later, open **Terminal (Admin)** and paste:

```powershell
Get-Disk | Format-Table Number, FriendlyName, BusType, PartitionStyle, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}} -AutoSize
Get-Partition | Format-Table DiskNumber, PartitionNumber, DriveLetter, Type, @{n='SizeGB';e={[math]::Round($_.Size/1GB,1)}} -AutoSize
Get-Volume | Where-Object DriveLetter | Format-Table DriveLetter, FileSystemLabel, FileSystem, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}}, @{n='FreeGB';e={[math]::Round($_.SizeRemaining/1GB)}} -AutoSize
"Firmware: $env:firmware_type"; Confirm-SecureBootUEFI
manage-bde -status
```

## 2. Safety first
1. **Make sure F: is really empty.** Open F: in File Explorer. It should show no files (on 2026-12-15 it had 232 of 232 GB free). If anything is there that someone wants, copy it elsewhere first.
2. **BitLocker:** off on every drive on Eli, so there's no recovery key to save. (If anyone turns it on later, save the key before changing the boot setup.)
3. **Windows recovery USB** (optional but good): Start → type *Recovery Drive* (*Lecteur de récupération*) → follow it, with a spare USB stick (16 GB+, gets erased). It can repair Windows' startup if anything ever goes wrong.
4. **Test the boot menu key.** Restart, tap **F11** while the ASRock logo shows. A list with *Windows Boot Manager* should appear. Pick it to continue into Windows. Visible check: the menu appears.

## 3. Empty the spare Samsung SSD (Windows Disk Management)
This wipes only the Samsung. Check the name and size at every click.

1. Right-click Start → **Disk Management** (*Gestion des disques*).
2. In the lower half, find the disk of **232 GB** (*232,88 Go*). Right-click its grey label on the left (*Disque 1* or another number) → **Properties** (*Propriétés*). The title must say **Samsung SSD 850 EVO 250GB**. If not, close it and find the right one.
3. On that disk, right-click the **F: "SSD SATA"** partition → **Delete Volume** (*Supprimer le volume*) → Yes.
4. If a small **0.5 GB** partition remains on the same disk, delete it the same way. If Windows won't let you (the menu item is greyed out), leave it and tell me; Ubuntu's installer can handle it.
5. When the whole disk shows **Unallocated** (*Non alloué*), right-click the disk label → **Convert to GPT Disk** (*Convertir en disque GPT*). (The Samsung uses the older **MBR** layout; GPT is the modern one that UEFI expects.)

Visible check: the Samsung disk shows one black bar, **232.88 GB Unallocated**, and F: is gone from File Explorer. C:, D: and E: look exactly as before.

Don't format it in Windows; the Ubuntu installer will use it.

## 4. Make the Ubuntu USB stick
1. Download **ubuntu-26.04.1-desktop-amd64.iso** from https://ubuntu.com/download/desktop (about 6 GB).
2. Check the download isn't damaged. In PowerShell, in your Downloads folder:
   ```powershell
   Get-FileHash .\ubuntu-26.04.1-desktop-amd64.iso -Algorithm SHA256
   ```
   Compare the long number with the line for this file in `SHA256SUMS` at https://releases.ubuntu.com/26.04.1/. They must match exactly.
3. Write the ISO to a USB stick (8 GB+, gets erased) with **Rufus** (https://rufus.ie, the tool Ubuntu's own guide names on Windows): pick the stick, pick the ISO, partition scheme **GPT**, target **UEFI**, click Start, and accept "ISO image mode" if asked.

## 5. Start the installer from the USB
1. **Unplug the two USB My Passport drives** (H: and I:) so they can't be picked by mistake.
2. Plug the Ubuntu stick in. Restart and tap **F11**.
3. Pick the USB entry (often "UEFI: <stick name>"). **Leave Secure Boot on.** Ubuntu boots with it.
4. Choose **Try or Install Ubuntu**. Visible check: the Ubuntu desktop appears with an installer window.

If the stick won't start with a "Secure Boot violation" message, **don't turn Secure Boot off**. Stop and tell me. (Microsoft changed its Secure Boot certificates in 2026, and a few PCs need a firmware update first.)

## 6. Find the Samsung's Linux name
Linux names drives differently from Windows: SATA drives are `sda`, `sdb`…, NVMe drives `nvme0n1`, `nvme1n1`…, and their partitions add a number (`sda1`, `nvme0n1p1`).

Before going on in the installer, open a **Terminal** from the "Try Ubuntu" desktop (Ctrl+Alt+T) and run:
```bash
lsblk -d -o NAME,MODEL,SIZE
```
Visible check: one line says **Samsung SSD 850 EVO** with about **232.9G**. Note its NAME (for example `sda` or `sdb`). That's the only drive you'll touch from here on.

## 7. Go through the installer
Language, keyboard, internet (Wi-Fi or cable is fine), **Install Ubuntu**, **Interactive installation**, **Default selection** of apps. On *Optimise your computer*, tick **both** boxes (third-party drivers and media formats).

### Disk setup: Manual partitioning
On *Disk setup*, choose **Manual partitioning**. (Not "Erase disk". Not "Install alongside": it might pick a Windows drive.)

1. In the list, find the Samsung's name from step 6 (it was **sdb** on Eli). Under it you should see a tiny **16.76 MB** partition (Windows made it when converting to GPT; leave it alone) and **Free space ≈ 250 GB** (Linux counts in decimal GB, Windows in binary, hence 250 vs 232).
   - If it shows old partitions instead (step 3 couldn't delete them), select the Samsung drive itself and use **New partition table**. Only on the Samsung.
2. **First**, open **Device for boot loader installation** at the bottom and pick the **Samsung** (`sdb`). Not an NVMe drive, not sda.
   This installer has no "EFI System Partition" type in its list: choosing the boot loader device is what makes it. Visible check: a new **~1 GB vfat** partition with mount point **/boot/efi** appears under the Samsung.
3. Select the remaining **Free space** on the Samsung, press **+**, keep the full size, *Used as* **Ext4**, *Mount point* **/**, OK.
4. Leave every partition on the other drives exactly as it is: don't tick *Format* on any of them. No swap partition is needed: Ubuntu makes a swap file by itself. If a USB drive is still listed (a 4 TB or 1 TB `sdc`/`sdd` with ntfs), you can unplug it now.
5. Click **Next**. The summary lists what will be written. Check that **only the Samsung** appears in it, and nothing says ntfs.

Then make your user (name, password), pick the time zone **Toronto**, and **Install**. When it says to restart, remove the USB stick and press Enter.

## 8. Put Windows back first in the boot order
The installer usually puts *ubuntu* first in the boot list. Put it back so everyone else sees Windows start as before:
1. While restarting, press **F2** or **Del** to open the ASRock BIOS setup.
2. Go to the **Boot** tab. Set **Boot Option #1 = Windows Boot Manager**. Leave *ubuntu* in a lower place.
3. **F10**, then Yes, to save and exit.

Visible check: with no key pressed, Windows starts just like before. With **F11**, *ubuntu* is in the list and starts Ubuntu.

That's the daily routine for Karl: restart, tap **F11**, pick **ubuntu**. Everyone else just turns the PC on.

## 9. First start of Ubuntu: three small settings
Open **Terminal** (Ctrl+Alt+T).

1. **Keep Windows' clock right.** Windows stores local time in the motherboard clock, Ubuntu stores UTC. Make Ubuntu use local time too:
   ```bash
   sudo timedatectl set-local-rtc 1 --adjust-system-clock
   timedatectl    # check: "RTC in local TZ: yes"
   ```
   Ubuntu prints a warning about this; it's expected on dual-boot PCs.
2. **Stop Ubuntu's updates from moving itself first in the boot order** (so a later GRUB update doesn't surprise other users):
   ```bash
   echo "grub-efi-amd64 grub2/update_nvram boolean false" | sudo debconf-set-selections
   ```
3. **Update Ubuntu:**
   ```bash
   sudo apt update && sudo apt full-upgrade
   ```

**Leave the Windows drives alone from Ubuntu.** The file manager will show C:, D: and E: in its side bar; don't open them or write to them. Windows' **Fast Startup** keeps them half-closed between sessions, and writing to them from Linux could damage other people's files. Keeping them closed is why we don't need to change Fast Startup in Windows.

Visible check, and paste the output in the project thread:
```bash
lsb_release -d; uname -r
lsblk -o NAME,MODEL,SIZE,FSTYPE,MOUNTPOINTS
findmnt /boot/efi
```
Expected: Ubuntu 26.04.1 LTS, kernel 7.0.x, and both `/` and `/boot/efi` on the Samsung (`sdX2` and `sdX1`).

If `/boot/efi` shows an **nvme** partition instead, the installer put GRUB in Windows' ESP. Windows still works (it only adds an `ubuntu` folder there), but tell me and I'll give the steps to move it to the Samsung.

Then go to [step 2](step2-pytorch-rocm.md), starting at its step 1.

## Note for step 2: Secure Boot and the AMD driver
With Secure Boot on, Ubuntu only loads drivers that are signed. AMD's `amdgpu-dkms` driver (step 2) is built on Eli, so Ubuntu signs it with a local key called a **MOK** and asks you to make a one-time password during the install. At the next restart a **blue "Perform MOK management" screen** appears: choose *Enroll MOK* → *Continue* → *Yes*, type that password, then *Reboot*. This happens once and only affects Ubuntu.

## Getting back to Windows, and undoing everything
- **Back to Windows:** just restart. Windows is first in the boot order.
- **Remove Ubuntu completely:** in Windows Disk Management, delete the two partitions on the Samsung (1 GB and ~232 GB) and make a new empty volume if you want F: back. In the BIOS boot list, remove *ubuntu* if it's still there. The Windows drives were never touched, so nothing else is needed.

## What other users see
- Nothing new at start-up: Windows starts as before, same speed, same clock.
- F: (the empty spare) is gone from File Explorer.

## Fallback: option B (Ubuntu on D:'s drive)
Only if the Samsung fails or turns out too small. D: is on its own NVMe drive (TEAM, 785 GB free on 2026-12-15).
1. Back up anything important on D: to an external drive; it holds other people's files.
2. Disk Management → right-click D: → **Shrink Volume** (*Réduire le volume*) → **204800** MB (200 GB). Visible check: **200 GB Unallocated** after D:.
3. Follow steps 4 to 9 above, but in steps 6 and 7 use the **TEAM** drive and its **Free space**, and set the boot loader device to the TEAM drive.
4. To undo: delete the two Ubuntu partitions, then right-click D: → **Extend Volume** (*Étendre le volume*).

## Sources
- [Install Ubuntu Desktop (Ubuntu docs)](https://ubuntu.com/desktop/docs/en/latest/tutorial/install-ubuntu-desktop/)
- [BitLocker during Ubuntu installation (Ubuntu docs)](https://ubuntu.com/desktop/docs/en/26.04/reference/bitlocker-during-ubuntu-installation/)
- [Ubuntu 26.04.1 LTS released](https://discourse.ubuntu.com/t/ubuntu-26-04-1-lts-released/86808)
- [Microsoft UEFI CA rotation: what it means for Ubuntu users](https://discourse.ubuntu.com/t/microsoft-uefi-ca-rotation-what-it-means-for-ubuntu-users-and-vendors/82652)
- [Bug 2070279: installer ignores the boot loader device (legacy BIOS case)](https://bugs.launchpad.net/bugs/2070279), why step 9 checks where `/boot/efi` ended up
- [AMD amdgpu-install 31.70 for Ubuntu (jammy, noble, resolute)](https://repo.radeon.com/amdgpu-install/31.70/ubuntu/)
- [ROCm 10.2.0 compatibility matrix](https://rocm.docs.amd.com/en/docs-10.2.0/compatibility/compatibility-matrix.html)

## Results
- 2026-12-15: drives checked (table above). Option A chosen: Samsung SSD 850 EVO 250 GB spare.
- 2026-12-15: installed. Ubuntu 26.04.1 LTS, kernel 7.0.0-48-generic. Samsung is `sdb`: `sdb1` 16 MB (Windows reserved), `sdb2` 1 GB vfat `/boot/efi`, `sdb3` 231.8 GB ext4 `/`. Windows' ESP (`nvme0n1p1`) untouched.
- Linux names on Eli: `sda` WD 1 TB SATA (E:), `sdb` Samsung (Ubuntu), `nvme0n1` WD_BLACK (C:), `nvme1n1` TEAM (D:). USB drives come after (`sdc`, `sdd`) and Ubuntu opens them by itself; only write to them after a safe removal in Windows.
