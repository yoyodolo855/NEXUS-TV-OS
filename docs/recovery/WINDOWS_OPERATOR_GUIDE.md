# Windows 11 operator guide: extracting evidence from the box

Written for someone who does not normally use a command line. Every command is
given in full. Where a command is **read-only** it says so. Where a command
**changes** something it says so and you should stop and decide.

Nothing here writes a partition. If any step surprises you, stop and send the
output rather than trying the next step.

---

# Part 0 — What you are collecting, and why

| Goal | Method | Risk |
|---|---|---|
| Bootloader environment (`kernel_addr_r`, `bootcmd`, …) | fastboot console | none (read-only) |
| Whether the box returns to Android after a mode change | observe | none |
| Hardware inventory | the repo's collector | none (read-only) |
| Live `/proc/cmdline`, memory map, partitions | ADB | none (read-only) |
| **A diagnostic kernel in RAM** | last, separately approved | this is the real experiment |

Collect Parts 1–5 first. They are all read-only and they answer most open
questions. Part 6 is the actual boot attempt and needs its own decision.

---

# Part 1 — One-time setup on Windows 11

## 1.1 Install the platform tools (gives you `adb` and `fastboot`)

1. Open Edge or Chrome and go to: `https://developer.android.com/tools/releases/platform-tools`
2. Click **Download SDK Platform-Tools for Windows**. Accept the licence.
3. Unzip the downloaded file. You get a folder named `platform-tools`.
4. Move that whole folder to `C:\platform-tools` so the file path is
   `C:\platform-tools\adb.exe`.

## 1.2 Make the tools available in every terminal

One-time step. Without it, `adb` only works while you are inside
`C:\platform-tools`, and the inventory collector in Part 5.4 will not find it.

1. Press **Win + R**, type `cmd`, press **Enter**.
2. Type this and press Enter:
   ```
   setx PATH "%PATH%;C:\platform-tools"
   ```
   You should see `SUCCESS: Specified value was saved.`
3. **Close the black window and open a new one** (Win + R, `cmd`). This matters:
   an already-open window keeps the old setting.
4. Check it in the **new** window:
   ```
   adb version
   ```
   Expect a line like `Android Debug Bridge version 1.0.41`.

If `setx` fails because the command line is too long, use this instead:
1. Press **Win**, type `environment`, choose **Edit the system environment variables**.
2. Click **Environment Variables…**, select **Path** under *User variables*, click **Edit**.
3. Click **New**, type `C:\platform-tools`, click OK on all three dialogs.
4. Open a new terminal and check `adb version` again.

## 1.3 Give the inventory collector a fallback copy

The Part 5.4 script looks for `adb` on PATH first and then for a copy inside the
repository. Doing both makes that step reliable. Only needed if you intend to run
Part 5.4:

1. Open `C:\` in File Explorer, copy the whole `platform-tools` folder.
2. Inside your extracted repository (Part 1.6), open the `tools` folder and paste
   it there, so the file path is
   `...\NEXUS-TV-OS-...\tools\platform-tools\adb.exe`.

## 1.4 Confirm USB driver works (only needed for fastboot)

Windows usually finds the device itself. If `fastboot devices` (Part 2) prints
nothing while the box is in fastboot, install the Google USB Driver:

1. Go to `https://developer.android.com/studio/run/win-usb`
2. Download **Google USB Driver**, unzip.
3. Right-click the extracted `android_winusb.inf` → **Install**.
4. Retry the step that failed.

## 1.5 A place to save output

Create a folder for the evidence:
```
mkdir C:\nexus-evidence
```
Every command below that produces output also tells you to save it there.

## 1.6 Only needed for the inventory step (Part 5.4): get the repository

Part 5.4 uses scripts from this project. You do **not** need Git.

1. Open `https://github.com/yoyodolo855/NEXUS-TV-OS` in a browser.
2. Click the green **Code** button, then **Download ZIP**.
3. Right-click the downloaded file → **Extract All** → extract to `C:\nexus-repo`.
4. You should now have a folder like `C:\nexus-repo\NEXUS-TV-OS-feature-phase4-host`
   inside it. The exact name does not matter; you will use its path in Part 5.4.

If you prefer Git and have it installed:
```
cd C:\
git clone -b feature/phase4-host https://github.com/yoyodolo855/NEXUS-TV-OS.git nexus-repo
```

## 1.7 Only needed for the inventory summary: Python 3

Windows 11 does **not** include Python. Part 5.4 needs it to reduce the
inventory to a summary that is safe to send. Install it once:

1. Press **Win + R**, type `cmd`, press Enter.
2. Type this and press Enter:
   ```
   winget install --id Python.Python.3.12 -e
   ```
3. Close the black window and open a **new** one (Win + R, `cmd`). The new
   window is needed so it sees the newly installed program.
4. Check it:
   ```
   python --version
   ```
   Expect something like `Python 3.12.x`. If it says "not recognized", the new
   window was not opened — close and reopen the terminal.

If `winget` is unavailable, download from `https://www.python.org/downloads/windows/`,
run the installer, and **tick "Add python.exe to PATH"** on the first screen.

If you cannot install Python, skip Part 5.4 and tell me: the raw inventory files
contain the box's serial number, so they must not be sent as they are, and I will
give you a different way to do that one step.

---

# Part 2 — The cable, and entering the bootloader

## 2.1 What "USB 2.0 next to reset" means here

You said the cable goes into the **USB 2.0 port next to the reset hole**. That is
the right port: it is the OTG port, and it is the same one the backup used.

**Use a data cable.** Many USB-C cables are charge-only and will show nothing.
If the PC never lists a device in Part 2.3, try a different cable before
concluding anything.

## 2.2 Before you connect: record the current state

With the box running Android and on your Wi-Fi:

```cmd
adb connect 192.0.2.10:5555
adb devices
```
- If it prints `192.0.2.10:5555   device`, good.
- If the IP is different, find it: on the box, **Settings → Network → your Wi-Fi
  → IP address**. Use that instead of the address above.

Then save the starting evidence:
```cmd
adb shell getprop ro.boot.bootreason > C:\nexus-evidence\bootreason-before.txt
```
The command line itself needs root, which Part 5 covers.

## 2.3 Enter the bootloader

**This reboots the box.** It is reversible: a normal reboot returns to Android.

1. Plug the USB-C end into the box's **USB 2.0 port next to the reset hole**, and
   the other end into the PC.
2. In the terminal:
   ```
   adb reboot bootloader
   ```
3. The box screen goes black or shows a logo. **ADB stops working — that is
   normal.**
4. Wait 15 seconds, then:
   ```
   fastboot devices
   ```
   - Expected: a line like `1234567890abcdef   fastboot`.
   - **Write down your box's serial first.** Get it with
     `adb shell getprop ro.serialno` while the box is in Android, or read the
     `serialno` line of `fastboot getvar all`. If a tool later reports a serial
     and it is not that value, the PC is talking to a different device — stop
     before going further.
   - **If nothing appears**: the box may be in a different mode, or the cable is
     charge-only. Unplug, hold the power button 10 seconds, power on normally,
     and try again with a different cable. Do not continue to Part 3.
   - **If `fastboot devices` shows the serial but every command fails**, that is
     the state measured on 2026-12-28 and it is not a cable fault: the Android-era
     USB port runs in host mode. The way past it is MaskROM entry, written out in
     [FAILED_HANDOFF_RECOVERY.md § 7.3.1](FAILED_HANDOFF_RECOVERY.md#731-entering-maskrom-on-this-unit-step-by-step).

---

# Part 3 — Reading the bootloader environment (read-only, the important part)

With `fastboot devices` showing a device, run each of these. Each one is a
**read**. None of them changes anything.

```cmd
fastboot getvar all > C:\nexus-evidence\getvar-all.txt 2>&1
```

That single command usually prints every variable the bootloader exposes. Then
run these individually so the answer is unambiguous:

```cmd
fastboot getvar product
fastboot getvar version-bootloader
fastboot getvar max-download-size
fastboot getvar secure
fastboot getvar unlocked
fastboot getvar partition-type:boot
fastboot getvar partition-size:boot
fastboot getvar partition-type:misc
fastboot getvar partition-size:misc
```

## 3.1 What I need most

Send me the contents of `getvar-all.txt`, or at minimum the output of:

| Variable | What it tells us |
|---|---|
| `kernel_addr_r` | **the single most valuable value** — where the kernel loads |
| `ramdisk_addr_r` | where the ramdisk loads |
| `fdt_addr_r` | where the device tree loads |
| `bootcmd` | which boot path runs |
| `product` / `version-bootloader` | confirms the loader build |
| `secure` / `unlocked` | whether a load is permitted at all |
| `max-download-size` | whether our 36 MB image can even be transferred |

**Important:** `fastboot getvar` prints variables the fastboot protocol exposes.
If `kernel_addr_r` comes back as `unknown variable`, that is expected — the
environment lives in the bootloader console, not in fastboot. In that case go to
Part 4.

## 3.2 Do NOT run these

- `fastboot flash …` — writes a partition
- `fastboot erase …` — destroys a partition
- `fastboot oem …` — may change lock state
- `fastboot flashing lock` / `unlock` — may make the box unbootable
- `fastboot boot …` — on this board it resets rather than running the image

---

# Part 4 — The bootloader console (only if Part 3 did not give the addresses)

If `getvar` did not reveal `kernel_addr_r`, the values live in the bootloader's
command line. Reaching it needs **either** a serial console **or** interrupting
the boot from the loader's own prompt. You do not have a serial adapter, so try
this only if you can see a prompt on screen.

1. Power off. Plug in the USB cable (PC end first, then the box).
2. Power on while **holding nothing**, and watch the TV. On many Rockchip boxes
   a message like `Hit any key to stop autoboot` appears for 1–2 seconds.
3. If you see it, connect a **USB keyboard** to the box's other USB port and press
   a key.
4. If you get a prompt starting with `=>`, collect these **read-only** commands:
   ```
   printenv kernel_addr_r
   printenv ramdisk_addr_r
   printenv fdt_addr_r
   printenv bootcmd
   printenv bootargs
   printenv
   ```
   Photograph the screen — you do not need to type the output anywhere.
5. To leave safely: type `reset` and press Enter.

**Never type `saveenv`.** It writes the environment to the box permanently.

If no prompt appears, skip this part. It is not required — the addresses are
already known from the loader's own code and were recorded on 2026-12-26.

---

# Part 5 — Read-only evidence over ADB (safe, do this regardless)

Back in Android (power-cycle if needed), reconnect:

```cmd
adb connect 192.0.2.10:5555
adb devices
```

`adb root` is required: without it, `/proc/cmdline` returns `Permission denied`.
It restarts the ADB daemon, so the device disappears for 2-3 seconds. Wait, then
reconnect **before** running anything else:

```cmd
adb root
timeout /t 5 /nobreak >nul
adb connect 192.0.2.10:5555
adb wait-for-device
adb shell "getprop ro.boot.bootreason"
```

If `adb connect` says `already connected`, that is fine. If `adb wait-for-device`
never returns, run `adb devices`; an empty list means the box dropped off Wi-Fi —
check the IP on the TV.

## 5.1 Save the facts I need

Run these one at a time and save each output.

```cmd
adb shell cat /proc/cmdline > C:\nexus-evidence\cmdline.txt
adb shell cat /proc/iomem > C:\nexus-evidence\iomem.txt
adb shell cat /proc/meminfo > C:\nexus-evidence\meminfo.txt
adb shell cat /proc/partitions > C:\nexus-evidence\partitions.txt
adb shell ls -la /sys/fs/pstore/ > C:\nexus-evidence\pstore.txt
adb shell cat /proc/version > C:\nexus-evidence\version.txt
adb shell "sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/misc /dev/block/by-name/recovery /dev/block/by-name/vbmeta /dev/block/by-name/dtbo" > C:\nexus-evidence\hashes.txt
```

These are all text, so `cmd` redirection is fine. The files may end lines with
CRLF on Windows; that does not matter for reading them, and `sha256sum` output is
compared as text, not as a byte-exact file.

## 5.2 The BCB check (proves the box is in a clean state)

Binary data must not go through `cmd` redirection; it can be altered on the way
and the result would look corrupted when it is not. Use `exec-out`, which gives
the raw bytes, and write them from PowerShell:

```powershell
cd C:\platform-tools
$bytes = .\adb.exe exec-out "dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null"
[System.IO.File]::WriteAllBytes("C:\nexus-evidence\bcb.bin", [byte[]]$bytes)
```

`[System.IO.File]::WriteAllBytes` is used instead of `>` because PowerShell 5.1
redirection rewrites native command output (line endings and encoding), which
would corrupt this byte-exact read on a Windows 11 default install.

Then inspect it:

```powershell
(Get-Item C:\nexus-evidence\bcb.bin).Length
Format-Hex C:\nexus-evidence\bcb.bin
```

Expected: length **512** and every byte `00`. If the length is not 512, the read
failed — tell me rather than retrying. If any byte is not `00`, that is a pending
bootloader command: **stop and send the hex**.

## 5.3 Compare against the baseline I already recorded

Send me `hashes.txt`. Expected values (recorded 2026-12-26):

| Partition | Expected |
|---|---|
| boot | `23819e21961248597dfd3fe99c48d5b60687dd248ec9289a4fbf16044602c33a` |
| uboot | `b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c` |
| recovery | `9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51` |
| vbmeta | `76ff77959f2451ee3838de5b2d90a0e21017345cac4f7ce56c9da7a630edc752` |
| dtbo | `59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d` |
| misc | differs from the backup (the earlier restore test wrote it) — **compare the BCB, not `misc`** |

## 5.4 The inventory collector (yes, run it)

It is read-only and it collects everything a hardware survey needs.

First find out the exact folder you extracted in Part 1.6. In the terminal:
```cmd
dir C:\nexus-repo
```
You will see one folder name, for example `NEXUS-TV-OS-feature-phase4-host`.
Use that name wherever `REPO` appears below.

Run the collector:
```cmd
powershell -ExecutionPolicy Bypass -File "C:\nexus-repo\REPO\scripts\host\collect-inventory.ps1" -Serial 192.0.2.10:5555 -Out C:\nexus-evidence\inventory
```
It prints a folder name when it finishes. Note it; it looks like
`C:\nexus-evidence\inventory\2026-12-27-xxxx`.

**Do not send the raw files** — they can contain the serial number. Reduce them
to a safe summary instead (needs Python from Part 1.7):
```cmd
python "C:\nexus-repo\REPO\scripts\host\summarize-inventory.py" C:\nexus-evidence\inventory\THE-FOLDER-NAME
```
Replace `THE-FOLDER-NAME` with the one the collector printed.

Send me **only** that summary. If Python is not available, skip this part and say
so — do not send the raw files.

---

# Part 6 — The recovery test (separate decision, do not rush)

You asked whether to run the recovery test. My recommendation: **yes, one
specific part of it**, and no more.

## 6.1 What is safe to test now

**A warm reboot cycle.** This is what was already done successfully on
2026-12-25 and it proves the log capture works.

```cmd
adb reboot
```
Wait ~30 seconds, then:
```cmd
adb connect 192.0.2.10:5555
adb root
adb shell ls -la /sys/fs/pstore/
adb pull /sys/fs/pstore/console-ramoops-0 C:\nexus-evidence\
```
Send me the `ls` output and the first 20 lines of the file:
```cmd
powershell -Command "Get-Content C:\nexus-evidence\console-ramoops-0 -TotalCount 20"
```

If you prefer a one-line answer, the project ships a small classifier. It needs
the binary, which I can build for you, or Rust 1.75+ to build it from
`tools/nexus-pstore`:
```cmd
nexus-pstore --console C:\nexus-evidence\console-ramoops-0 --pmsg C:\nexus-evidence\pmsg-ramoops-0
```
It prints `VERDICT: DIAGNOSTIC_RAN`, `STOCK_RAN` or `UNDETERMINED` and the detail
lines that matter, including which device tree the loader passed.

## 6.2 What NOT to test yet

| Do not do | Why |
|---|---|
| Write any partition back | You have one verified backup and no proven recovery |
| Enter MaskROM / `rkdeveloptool` | Untested; the loader blob has never been used |
| Factory reset | Destroys data with no benefit to this work |
| Cold power-cycle while a diagnostic kernel might be running | Loses the only evidence |

---

# Part 7 — Sending everything to me

When you are done, send:

1. `getvar-all.txt` (Part 3)
2. The five saved facts: `cmdline.txt`, `iomem.txt`, `partitions.txt`, `hashes.txt`, `pstore.txt` (Part 5.1)
3. `bcb.bin` shown as hex (Part 5.2) — or just say "all zeros"
4. The inventory **summary** only (Part 5.4)
5. The pstore `ls` output (Part 6.1)
6. A photo of the bootloader screen if you reached a prompt (Part 4)

**Do not send** `getvar all` if it contains a serial number — redact the
`serialno` line first. Nothing else here is sensitive.

---

# Part 8 — Quick reference

| I want to… | Command |
|---|---|
| See if the box is reachable | `adb devices` |
| Reboot into bootloader | `adb reboot bootloader` |
| See if fastboot works | `fastboot devices` |
| Dump all bootloader variables | `fastboot getvar all` |
| Leave bootloader | `fastboot reboot` |
| Return to normal Android | hold power 10 s, power on |
| Check the box is clean | the `bcb.bin` check in Part 5.2 |

## If something goes wrong

| Symptom | Do this |
|---|---|
| `fastboot devices` prints nothing | try another cable; try another USB port (use USB 2.0, not 3.0) |
| Box stuck on a logo | hold power 10 s, power on. It boots Android from the untouched `boot` partition |
| ADB "cannot connect" | the IP changed — check Settings on the box |
| `Permission denied` reading `/proc/cmdline` | run `adb root` first |
| Box does not come back after 2 power cycles | **stop, do not try more**, and contact me before anything else |

---

# What I expect each part to tell us

| Part | Expected outcome |
|---|---|
| 3 | `getvar all` lists the partitions and probably not the load addresses |
| 5.1 | `cmdline.txt` shows the loader's merged arguments — confirms the analysis |
| 5.2 | BCB all zeros — the box is clean for an attempt |
| 5.3 | All hashes match the baseline — nothing has drifted |
| 5.4 | Confirms RAM, Wi-Fi, SoC identity from the box itself |
| 6.1 | pstore still captures a warm reboot |

If all six come back as expected, the only thing left before a RAM-boot attempt
is your explicit decision to run it, with the artifact and command line already
prepared.
