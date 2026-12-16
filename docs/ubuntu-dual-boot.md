# Install Ubuntu next to Windows on Eli (dual boot)

Goal: Eli starts Windows exactly as before for everyone, and Karl can choose to start **Ubuntu 26.04.1 LTS** instead. Ubuntu lives on the **D:** drive's disk, not on C:. Step 2 ([step2-pytorch-rocm.md](step2-pytorch-rocm.md)) runs on this Ubuntu.

Rule for this guide: **almost no effect on the Windows install.** Eli is shared, so nothing here turns off BitLocker, turns off Secure Boot, changes Fast Startup, touches C:, or makes other people see a new menu at boot.

Checked against Ubuntu's and AMD's pages on 2026-12-16. Words in **bold** the first time are in [glossary.md](glossary.md).

## Which Ubuntu
**Ubuntu 26.04.1 LTS** (desktop, amd64), released August 2026. Its normal **kernel** 7.0 is what ROCm 10.2 needs for the RX 9070 XT, so step 2's HWE-kernel detour isn't needed. AMD's driver folder has a `resolute` (26.04) version, which step 2 uses.

## How it works, in one paragraph
A PC with **UEFI** firmware (the modern BIOS) starts by reading a small **EFI system partition (ESP)** on a disk. In it, each OS keeps its **bootloader**: Windows has *Windows Boot Manager*, Ubuntu has **GRUB**. The firmware keeps a list of these bootloaders and a **boot order**; the first one in the list starts by itself. A **boot menu key** (F8, F11 or F12, depending on the motherboard) shows the list once, so you can pick another without changing the order.

So "dual boot" means: put Ubuntu's partitions and bootloader somewhere, and decide how you pick between them.

## The options, from least to most effect on Windows

| # | Where Ubuntu goes | Its bootloader | How you pick Ubuntu | What changes for Windows and other users |
| --- | --- | --- | --- | --- |
| **A** | A new SSD just for Ubuntu | Its own ESP on the new SSD | Boot menu key | Nothing on the Windows disks. Costs a drive (1 TB NVMe) and needs a free M.2 slot. |
| **B** ✅ | Free space made by shrinking D: | Its own ESP on D:'s disk | Boot menu key | D: gets smaller. C:, Windows' ESP and the boot order stay as they are. Others see nothing. |
| C | Free space made by shrinking D: | Shared: added to Windows' ESP | Boot menu key | As B, plus an `ubuntu` folder inside Windows' ESP. The only choice if D: and C: are on the same disk. Others see nothing. |
| D | Same as B or C | Same as B or C | GRUB menu at every start, Windows chosen after 5 s | Everyone sees a menu at every start. Convenient for Karl, confusing for others. **Not recommended on Eli.** |

**Recommended: B** (or A if you'd rather buy a drive and not touch D: at all). If the check in step 1 shows D: is on the same physical disk as C:, B isn't possible and **C** is next best.

Not covered on purpose:
- **"Erase disk and install Ubuntu"** in the installer. It wipes a whole disk, including D:'s files. Never pick it on Eli.
- WSL (Linux inside Windows). It isn't dual boot.

What B still changes, honestly:
- D: shrinks by the size you give Ubuntu. Files on D: stay.
- The motherboard's boot list gains an "ubuntu" entry. The installer may put it first; step 8 puts Windows back first.
- If C: uses **BitLocker**, a change in the boot list *can* make Windows ask for the **recovery key** once at the next start. That's why step 2 saves the key before anything else.
- Windows' clock: Ubuntu and Windows read the hardware clock differently. Without step 9, Windows would show the wrong time (5 hours off) after Karl uses Ubuntu.

---

## 1. Check the disks in Windows (read only, changes nothing)
1. Right-click Start → **Terminal (Admin)** (or **Windows PowerShell (Admin)**).
2. Paste this block and press Enter:

```powershell
"== Disks =="
Get-Disk | Format-Table Number, FriendlyName, BusType, PartitionStyle, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}} -AutoSize
"== Partitions =="
Get-Partition | Format-Table DiskNumber, PartitionNumber, DriveLetter, Type, @{n='SizeGB';e={[math]::Round($_.Size/1GB,1)}} -AutoSize
"== Drive letters =="
Get-Volume | Where-Object DriveLetter | Format-Table DriveLetter, FileSystemLabel, FileSystem, @{n='SizeGB';e={[math]::Round($_.Size/1GB)}}, @{n='FreeGB';e={[math]::Round($_.SizeRemaining/1GB)}} -AutoSize
"== SSD or HDD =="
Get-PhysicalDisk | Format-Table DeviceId, FriendlyName, MediaType, BusType -AutoSize
"== Firmware and Secure Boot =="
"Firmware: $env:firmware_type"
Confirm-SecureBootUEFI
"== BitLocker =="
manage-bde -status
"== Motherboard =="
Get-CimInstance Win32_BaseBoard | Format-Table Manufacturer, Product -AutoSize
```

3. Copy all the output into the project thread. What I'll read from it:

| Line | What we want | Why |
| --- | --- | --- |
| Partitions: `DiskNumber` of C and D | **Different numbers** → option B. Same number → option C. | Tells whether D: is its own physical disk. |
| Disks: `BusType` of D:'s disk | NVMe or SATA SSD is best. HDD works but Ubuntu will be slow. | Speed. |
| Drive letters: `FreeGB` of D | At least 250 GB free. You had 824 GB on 2026-12-13. | Room for Ubuntu. |
| Disks: `PartitionStyle` | GPT | Needed for UEFI. |
| `Firmware:` | UEFI | Old "Legacy BIOS" mode would change the whole plan. |
| `Confirm-SecureBootUEFI` | True or False, just note it | We keep it as it is. |
| BitLocker: `Protection Status` for C: and D: | Note On/Off for each | Decides if step 2's recovery key is needed. D: with BitLocker on can still shrink; Ubuntu just won't read it. |
| Motherboard | Brand and model | Tells which key opens the boot menu. |

## 2. Safety first (before touching any disk)
1. **BitLocker recovery key** (only if step 1 says Protection On for C: or D:). In the admin terminal:
   ```powershell
   manage-bde -protectors -get C:
   ```
   The 48-digit number under **Numerical Password** is the key. Write it on paper (and do the same for D: if it's on). Also check it's listed at https://aka.ms/myrecoverykey under the Microsoft account of whoever set up Windows. Without this key, a recovery prompt would lock everyone out of Windows.
2. **Back up D:.** Ask the other users what they keep on D:, and copy anything that matters to an external drive. Shrinking is safe in normal cases, but D: holds other people's files.
3. **Windows recovery USB** (optional but good): Start → type *Recovery Drive* → follow it, with a spare USB stick (16 GB+, gets erased). It can repair Windows' startup if anything ever goes wrong.
4. **Find the boot menu key** for the motherboard from step 1. Usual keys: ASUS **F8**, MSI **F11**, Gigabyte **F12**, ASRock **F11**. Test it now: restart, tap the key while the logo shows, and you should see a list with *Windows Boot Manager*. Pick it to continue into Windows. Visible check: the menu appears.

## 3. Make room on D: (Windows Disk Management)
1. Right-click Start → **Disk Management**.
2. Find D:. Right-click it → **Shrink Volume…**
3. In *Enter the amount of space to shrink in MB*, type **204800** (200 GB). That's enough for Ubuntu, PyTorch and the datasets of Levels 3 and 4. Use 307200 (300 GB) if D: has plenty spare.
4. Click **Shrink**. Visible check: a black bar labelled **Unallocated, 200.00 GB** appears right after D:, and D: is 200 GB smaller.

Leave the unallocated space empty. Don't format it in Windows; the Ubuntu installer will use it.

If Windows offers less than you asked: stop and tell me. It's usually a file it can't move; there are safe fixes.

## 4. Make the Ubuntu USB stick
1. Download **ubuntu-26.04.1-desktop-amd64.iso** from https://ubuntu.com/download/desktop (about 6 GB).
2. Check the download isn't damaged. In PowerShell, in your Downloads folder:
   ```powershell
   Get-FileHash .\ubuntu-26.04.1-desktop-amd64.iso -Algorithm SHA256
   ```
   Compare the long number with the line for this file in `SHA256SUMS` at https://releases.ubuntu.com/26.04.1/. They must match exactly.
3. Write the ISO to a USB stick (8 GB+, gets erased) with **Rufus** (https://rufus.ie, the tool Ubuntu's own guide names on Windows): pick the stick, pick the ISO, partition scheme **GPT**, target **UEFI**, click Start, and accept "ISO image mode" if asked.

## 5. Start the installer from the USB
1. Plug the stick in. Restart and tap the boot menu key.
2. Pick the USB entry (often "UEFI: <stick name>"). **Leave Secure Boot as it is.** Ubuntu boots with Secure Boot on.
3. Choose **Try or Install Ubuntu**. Visible check: the Ubuntu desktop appears with an installer window.

If the stick won't start with a "Secure Boot violation" message, **don't turn Secure Boot off**: that can trigger BitLocker recovery for everyone. Stop and tell me. (Microsoft changed its Secure Boot certificates in 2026, and a few PCs need a firmware update first.)

## 6. Go through the installer up to the disk screen
Language, keyboard, internet (Wi-Fi or cable is fine), **Install Ubuntu**, **Interactive installation**, **Default selection** of apps. On *Optimise your computer*, tick **both** boxes (third-party drivers and media formats).

If a screen says **BitLocker is enabled**: don't turn BitLocker off. Pick the way to continue to **Manual partitioning** if there is one; otherwise quit the installer and tell me. Ubuntu's own guide says installing to a separate unencrypted disk is fine, which is option B.

## 7. Disk setup: Manual partitioning
On *Disk setup*, choose **Manual partitioning**. (Not "Erase disk". Not "Install alongside" either: manual lets you see and control exactly what happens.)

Linux names disks differently from Windows: NVMe drives are `nvme0n1`, `nvme1n1`… and their partitions `nvme0n1p1`, `p2`… SATA drives are `sda`, `sdb`. Recognise D:'s disk by its **size** from step 1, and the empty space as **Free space ≈ 200 GB**.

**Touch only the Free space.** Leave every existing partition (ntfs, fat32/vfat, and the small "unknown" one) exactly as it is: don't tick *Format* on any of them.

### Option B (D: on its own disk)
Select the **Free space** on D:'s disk and press **+** twice:

| # | Size | Used as | Mount point |
| --- | --- | --- | --- |
| 1 | 1 GB (1024 MB) | **EFI System Partition** | `/boot/efi` (set automatically) |
| 2 | All the rest | **Ext4** | `/` |

Then at the bottom, set **Device for boot loader installation** to **D:'s disk** (for example `nvme1n1`), not the Windows disk. This is what keeps GRUB off Windows' disk.

If the screen has no such box, or it only offers the Windows disk: stop and tell me before clicking Install. (The fallback is to unplug C:'s drive during the install; that's easy only if it isn't hidden under the graphics card.)

### Option C (D: on the same disk as C:)
Select the **Free space** and press **+** once: All of it, **Ext4**, mount point `/`. The installer adds GRUB to the existing ESP. This adds a folder; it doesn't change Windows' own files.

### Then
- No swap partition is needed: Ubuntu makes a swap file by itself.
- Click **Next**. The summary screen lists what will be written. Check that **only the new partitions** are listed as formatted, and nothing says ntfs. Then make your user (name, password), pick the time zone **Toronto**, and **Install**.
- When it says to restart, remove the USB stick and press Enter.

## 8. Put Windows back first in the boot order
The installer usually puts *ubuntu* first in the boot list. Put it back so everyone else sees Windows start as before:
1. While restarting, press **Del** (or F2) to open the BIOS setup.
2. Find **Boot** → **Boot Option Priorities** (name varies). Set **#1 = Windows Boot Manager**. Leave *ubuntu* in the list below it.
3. Save and exit (usually F10).

Visible check: with no key pressed, Windows starts just like before. With the boot menu key, *ubuntu* is in the list and starts Ubuntu.

That's the daily routine for Karl: restart, tap the boot menu key, pick **ubuntu**. Everyone else just turns the PC on.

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

Leave D: alone from Ubuntu. The file manager will show it in the side bar; don't open it or write to it. Windows' **Fast Startup** keeps it half-closed between sessions, and writing to it from Linux could damage other people's files. Keeping D: closed is why we don't need to change Fast Startup in Windows.

Visible check, and send me the output:
```bash
lsb_release -d; uname -r
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
findmnt /boot/efi
```
Expected: Ubuntu 26.04.1 LTS, kernel 7.0.x, and for option B, `/boot/efi` on D:'s disk (the same `nvmeXn1` as `/`).

Then go to [step 2](step2-pytorch-rocm.md), starting at its step 1.

## Note for step 2: Secure Boot and the AMD driver
With Secure Boot on, Ubuntu only loads drivers that are signed. AMD's `amdgpu-dkms` driver (step 2) is built on Eli, so Ubuntu signs it with a local key called a **MOK** and asks you to make a one-time password during the install. At the next restart a **blue "Perform MOK management" screen** appears: choose *Enroll MOK* → *Continue* → *Yes*, type that password, then *Reboot*. This happens once and only affects Ubuntu.

## Getting back to Windows, and undoing everything
- **Back to Windows:** just restart. Windows is first in the boot order.
- **Windows asks for a BitLocker recovery key:** type the 48-digit key from step 2. It asks once and then starts normally.
- **Remove Ubuntu completely (option B):** in Windows Disk Management, delete the two Ubuntu partitions on D:'s disk (1 GB and ~199 GB), then right-click D: → *Extend Volume* to take the space back. Remove the *ubuntu* entry in the BIOS boot list if it stays. Windows' own disk is untouched, so nothing else is needed.
- **Option C removal** also needs the `ubuntu` folder deleted from Windows' ESP. Ask me before doing it; it's a few commands.

## What other users see
- Option A, B or C with step 8 done: **nothing new.** Windows starts as before, same speed, same clock.
- D: is 200 GB smaller.
- Only if a BitLocker recovery prompt ever appears does anyone need the key. Keep the paper with the PC's papers.

## Sources
- [Install Ubuntu Desktop (Ubuntu docs)](https://ubuntu.com/desktop/docs/en/latest/tutorial/install-ubuntu-desktop/)
- [BitLocker during Ubuntu installation (Ubuntu docs)](https://ubuntu.com/desktop/docs/en/26.04/reference/bitlocker-during-ubuntu-installation/)
- [Ubuntu 26.04.1 LTS released](https://discourse.ubuntu.com/t/ubuntu-26-04-1-lts-released/86808)
- [Microsoft UEFI CA rotation: what it means for Ubuntu users](https://discourse.ubuntu.com/t/microsoft-uefi-ca-rotation-what-it-means-for-ubuntu-users-and-vendors/82652)
- [AMD amdgpu-install 31.70 for Ubuntu (jammy, noble, resolute)](https://repo.radeon.com/amdgpu-install/31.70/ubuntu/)
- [ROCm 10.2.0 compatibility matrix](https://rocm.docs.amd.com/en/docs-10.2.0/compatibility/compatibility-matrix.html)

## Results
(To fill in: D:'s disk and bus type, option used, partition sizes, any BitLocker prompt, output of the checks in step 9.)
