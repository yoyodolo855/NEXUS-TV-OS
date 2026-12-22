<#
.SYNOPSIS
  NEXUS TV OS: read-only hardware inventory collector (Windows host).

.DESCRIPTION
  Connects to the TV box over ADB and runs ONLY the read commands listed in
  scripts\device\inventory-sections.txt. Saves results to a folder on this PC,
  writes SHA-256 checksums and creates a .zip archive.

  It never writes to the TV box, never pushes files, never reboots it and
  never changes settings. It only uses root if you pass -AdbRoot or -Su.

.PARAMETER Serial    Device serial when more than one device is connected.
.PARAMETER Out       Output parent folder (default: .\inventory-output).
.PARAMETER AdbRoot   Try "adb root" first (userdebug/eng stock builds only).
.PARAMETER Su        Use an existing "su" binary on the box for root sections.
.PARAMETER SkipLarge Skip dumpsys package, logcat and the full device-tree dump.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\host\collect-inventory.ps1
#>
[CmdletBinding()]
param(
  [string]$Serial = "",
  [string]$Out = ".\inventory-output",
  [switch]$AdbRoot,
  [switch]$Su,
  [switch]$SkipLarge
)
$ErrorActionPreference = "Stop"
$ToolVersion = "0.1.0"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Sections = Join-Path $RepoRoot "scripts\device\inventory-sections.txt"

function Info($m) { Write-Host "[inventory] $m" }
function Fail($m, $code) { Write-Host "ERROR: $m" -ForegroundColor Red; exit $code }

if (-not (Test-Path $Sections)) { Fail "cannot read $Sections" 1 }

$adbCmd = Get-Command adb -ErrorAction SilentlyContinue
if (-not $adbCmd) {
  $local = Join-Path $RepoRoot "tools\platform-tools\adb.exe"
  if (Test-Path $local) { $adbExe = $local } else {
    Fail "adb not found. Install Google platform-tools (see docs\hardware\inventory\HOW_TO_RUN_INVENTORY.md)." 2
  }
} else { $adbExe = $adbCmd.Source }

$adbBase = @()
if ($Serial) { $adbBase = @("-s", $Serial) }

function Adb([string[]]$a) {
  $ErrorActionPreference = "Continue"
  $r = & $adbExe @adbBase @a 2>&1 | ForEach-Object { "$_" }
  return ($r -join "`n").Replace("`r", "")
}

# ---- device checks ----
$state = Adb @("get-state")
if ($state -match "unauthorized") { Fail "The TV box has not authorised this PC. On the TV, tick 'Always allow' and press OK, then run again." 4 }
if ($state -match "more than one") { Write-Host (Adb @("devices","-l")); Fail "More than one device. Re-run with -Serial <serial>." 1 }
if ($state.Trim() -ne "device") { Write-Host (Adb @("devices","-l")); Fail "No device in 'device' state (got: $state). Check cable/port or 'adb connect <ip>:5555'." 3 }

if ($AdbRoot) {
  Info "trying 'adb root' (only works on userdebug/eng builds)"
  Write-Host (Adb @("root"))
  Start-Sleep -Seconds 3
  Adb @("wait-for-device") | Out-Null
}

$rootMode = "none"
if ((Adb @("shell","id -u")).Trim() -eq "0") { $rootMode = "adbd" }
elseif ($Su) {
  if ((Adb @("shell","su 0 id -u")).Trim() -eq "0") { $rootMode = "su0" }
  elseif ((Adb @("shell","su -c 'id -u'")).Trim() -eq "0") { $rootMode = "suc" }
  else { Info "-Su given but su did not give root; root sections will be skipped" }
}
Info "root mode: $rootMode"

$devSerial = ((Adb @("get-serialno")).Trim()) -replace '[^A-Za-z0-9._-]', '_'
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$OutDir = Join-Path (Resolve-Path $Out).Path "inventory-$devSerial-$stamp"
$SecDir = Join-Path $OutDir "sections"
New-Item -ItemType Directory -Force -Path $SecDir | Out-Null
Info "output: $OutDir"

$repoCommit = "unknown"
try { $repoCommit = (& git -C $RepoRoot rev-parse HEAD 2>$null) } catch {}
@(
  "tool: nexus-tv-os collect-inventory.ps1 $ToolVersion",
  "repo_commit: $repoCommit",
  "sections_sha256: $((Get-FileHash -Algorithm SHA256 $Sections).Hash.ToLower())",
  "host_os: $([System.Environment]::OSVersion.VersionString)",
  "host_utc: $stamp",
  "adb_version: $((Adb @('version')) -replace "`n", ' ')",
  "root_mode: $rootMode",
  "devices:",
  (Adb @("devices","-l"))
) | Set-Content -Encoding UTF8 (Join-Path $OutDir "collection-info.txt")

function Run-Section($name, $needsRoot, $binary, $body) {
  if ($SkipLarge -and @("dumpsys_package","logcat","devicetree_props") -contains $name) {
    Add-Content (Join-Path $OutDir "skipped.txt") "SKIPPED (-SkipLarge): $name"; return
  }
  # Unix line endings, base64 on the command line; decoded on the device by
  # toybox. Nothing is pushed or written to the device.
  $bytes = [System.Text.Encoding]::UTF8.GetBytes(($body -replace "`r", "") + "`n")
  $enc = [Convert]::ToBase64String($bytes)
  $pipe = "sh"
  if ($needsRoot) {
    switch ($rootMode) {
      "adbd" { $pipe = "sh" }
      "su0"  { $pipe = "su 0 sh" }
      "suc"  { $pipe = "su -c sh" }
      default { Add-Content (Join-Path $OutDir "skipped.txt") "SKIPPED (needs root): $name"; return }
    }
  }
  $remote = "echo $enc | base64 -d | $pipe"
  if ($binary) {
    $file = Join-Path $SecDir "$name.bin"
    # Binary-safe capture: use cmd.exe redirection so PowerShell does not re-encode bytes.
    $serialArg = ""
    if ($Serial) { $serialArg = "-s `"$Serial`"" }
    & cmd.exe /c "`"$adbExe`" $serialArg exec-out `"$remote 2>/dev/null`" > `"$file`""
    $rc = $LASTEXITCODE
    if ((Test-Path $file) -and ((Get-Item $file).Length -eq 0)) { Remove-Item $file }
  } else {
    $file = Join-Path $SecDir "$name.txt"
    $ErrorActionPreference = "Continue"
    $text = & $adbExe @adbBase shell "$remote 2>&1" 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE
    [System.IO.File]::WriteAllText($file, (($text -join "`n").Replace("`r", "")) + "`n", (New-Object System.Text.UTF8Encoding($false)))
  }
  $size = 0; if (Test-Path $file) { $size = (Get-Item $file).Length }
  Add-Content (Join-Path $OutDir "section-status.txt") ("{0,-28} rc={1,-3} bytes={2}" -f $name, $rc, $size)
  Info ("{0,-28} {1,8} bytes" -f $name, $size)
}

# ---- parse sections file ----
$name = $null; $needsRoot = $false; $binary = $false; $body = New-Object System.Text.StringBuilder
foreach ($line in [System.IO.File]::ReadAllLines($Sections)) {
  if ($line.StartsWith("### ")) {
    if ($name) { Run-Section $name $needsRoot $binary $body.ToString() }
    $parts = $line.Substring(4).Trim() -split '\s+'
    $name = $parts[0]; $needsRoot = $parts -contains "root"; $binary = $parts -contains "binary"
    $body = New-Object System.Text.StringBuilder
  } elseif ($name) { [void]$body.AppendLine($line) }
}
if ($name) { Run-Section $name $needsRoot $binary $body.ToString() }

# ---- decode kernel config on host ----
foreach ($cfg in @("kernel_config.bin","kernel_config_root.bin")) {
  $src = Join-Path $SecDir $cfg; $dst = Join-Path $SecDir "kernel_config.txt"
  if ((Test-Path $src) -and -not (Test-Path $dst)) {
    try {
      $in = [System.IO.File]::OpenRead($src)
      $gz = New-Object System.IO.Compression.GzipStream($in, [System.IO.Compression.CompressionMode]::Decompress)
      $outS = [System.IO.File]::Create($dst); $gz.CopyTo($outS); $outS.Close(); $gz.Close(); $in.Close()
    } catch { Info "could not decompress $cfg" }
  }
}
$summary = Join-Path $SecDir "00_summary.txt"
if (Test-Path $summary) { Copy-Item $summary (Join-Path $OutDir "SUMMARY.txt") }

# ---- checksums + archive ----
$sums = Get-ChildItem -Recurse -File $OutDir | Where-Object { $_.Name -ne "SHA256SUMS" } | Sort-Object FullName | ForEach-Object {
  $rel = "./" + $_.FullName.Substring($OutDir.Length + 1).Replace("\", "/")
  "{0}  {1}" -f (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower(), $rel
}
[System.IO.File]::WriteAllLines((Join-Path $OutDir "SHA256SUMS"), $sums)
$zip = "$OutDir.zip"
Compress-Archive -Path $OutDir -DestinationPath $zip -Force

Write-Host ""
Info "DONE. Results folder : $OutDir"
Info "      Archive         : $zip"
Info "      Quick summary   : $(Join-Path $OutDir 'SUMMARY.txt')"
Info "PRIVACY: the archive contains serial numbers and MAC addresses. Share it privately."
