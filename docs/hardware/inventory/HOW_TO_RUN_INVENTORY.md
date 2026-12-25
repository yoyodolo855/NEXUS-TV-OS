# How to run the hardware inventory

This guide collects information about your X88 Pro TV box so the project can identify the exact hardware. **The tool only reads information. It does not change, install or erase anything on the box.**

It takes about 10 minutes the first time, and the tool itself runs for 2 to 5 minutes.

## What you need

- The TV box, switched on and connected to the TV.
- A host with ADB on the same trusted, isolated local network. The project phone already has ADB. Do not connect two powered USB-A ports; the OTG port and power wiring are unverified.
- A TV remote or a USB mouse plugged into the box.

## Step 1: Turn on USB/network debugging on the TV box

Why: the computer needs permission to ask the box questions.

1. On the box, open **Settings → Device Preferences → About** (on some stock firmware: **Settings → About**).
2. Select **Build** 7 times. A message says "You are now a developer".
3. Go back to **Device Preferences → Developer options**.
4. Prefer paired **Wireless debugging** if available. Use legacy **ADB over network** only on an isolated trusted network; stock authentication may be disabled. Never forward debugging ports to the internet. Turn debugging off again immediately after collection.
5. Note the box's IP address: **Settings → Network & Internet → (your Wi-Fi) → IP address**, e.g. `192.168.1.50`.

If you cannot find these menus, take a photo of the Settings screen and send it. Do not try other options.

## Step 2: Install ADB on the computer

ADB is Google's official tool for talking to Android devices.

### Windows

1. Download **SDK Platform-Tools for Windows** from Google's official page: <https://developer.android.com/tools/releases/platform-tools>.
2. Unzip it to `C:\platform-tools`.
3. Open **PowerShell** (Start menu → type `PowerShell` → Enter).
4. Run:
   ```powershell
   C:\platform-tools\adb.exe version
   ```
   **Success looks like:** `Android Debug Bridge version 1.0.41 ...`
   **If it fails:** check the folder name matches exactly.
5. Make it available everywhere for this window:
   ```powershell
   $env:Path += ";C:\platform-tools"
   ```

### Linux (Ubuntu/Debian)

```sh
sudo apt install adb git
adb version
```
**Success looks like:** `Android Debug Bridge version ...`

## Step 3: Get this project on the computer

**Easiest (no Git needed):** open <https://github.com/yoyodolo855/NEXUS-TV-OS> in a browser. Click the green **Code** button, then **Download ZIP**. Unzip the file and open a terminal (Linux) or PowerShell (Windows) inside the unzipped `NEXUS-TV-OS-main` folder.

**With Git over HTTPS:**
```sh
git clone https://github.com/yoyodolo855/NEXUS-TV-OS.git
cd NEXUS-TV-OS
```
(Windows: install Git from <https://git-scm.com/download/win> first.)

**If it fails:** check the URL, or use the ZIP method instead.

## Step 4: Connect to the box

For paired wireless debugging choose **Pair device with pairing code**. On the host run `adb pair IP:PAIRING_PORT` with the displayed address and enter the code privately at the prompt. Then use the connection port on the main debugging screen below. Port 5555 is only an example for legacy network debugging.
```sh
adb connect 192.168.1.50:5555
adb devices
```

**Success looks like:**
```
List of devices attached
192.168.1.50:5555   device
```
- If **`unauthorized`** appears, approve only your own host on the TV for that connection and run `adb devices` again.
- If the list is empty or connection fails, check the network, address and connection port. Stop if you cannot identify the intended box.

## Step 5: Run the inventory tool

### Windows (PowerShell, inside the NEXUS-TV-OS folder)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\host\collect-inventory.ps1
```

### Linux
```sh
./scripts/host/collect-inventory.sh
```

The tool prints one line per section, like `cpuinfo   4321 bytes`. Some sections say they were **skipped (needs root)**. That is normal.

**Success looks like** (at the end):
```
[inventory] DONE. Results folder : ./inventory-output/inventory-XXXX-20260101T120000Z
[inventory]       Archive         : ./inventory-output/inventory-XXXX-....tar.gz   (Windows: .zip)
```

### Optional: root sections

Stock X88 Pro firmware is often a `userdebug` build where `adb root` works. Root gives the full partition list, the device tree binary and kernel logs. It does not change anything on the box, but it restarts the ADB service. Only use it if you are comfortable:

```sh
./scripts/host/collect-inventory.sh --adb-root        # Linux
.\scripts\host\collect-inventory.ps1 -AdbRoot          # Windows
```
Afterwards you can run `adb unroot` to return ADB to normal.

## Step 6: Send the results

- Send the **archive file** (`.tar.gz` or `.zip`) privately. **Do not post it publicly**: it contains the box serial number and network (MAC) addresses.
- The maintainers extract it into `docs/hardware/inventory/reports/<date>/` and keeps only reviewed text in Git.

## Also very useful: photos (no tools needed)

Physical facts the software cannot prove. Please take clear, well-lit photos of:

1. The bottom label of the box.
2. The **circuit board, both sides**, after removing the case (usually 4 screws under the rubber feet). Do not unplug anything.
3. Close-ups of the markings on: the large central chip (RK3566), the **memory chips** next to it, the **eMMC** storage chip, the **Wi-Fi module** (small metal can or chip near the antenna), and any printed board name such as `X88PRO-RK3566-...-V1.x`.
4. Any 3- or 4-pin unpopulated header (possible serial console).

## Troubleshooting

| Problem | What to do |
|---|---|
| `adb: command not found` / not recognised | Repeat Step 2; on Windows run the `$env:Path` line again in the same window |
| `more than one device` | Run `adb devices`, then add `--serial <name>` (Linux) or `-Serial <name>` (Windows) |
| Script stops at one section for 2 minutes | It has a 120 s limit per section and continues; send the results anyway |
| PowerShell "running scripts is disabled" | Use the exact command in Step 5 including `-ExecutionPolicy Bypass` |
