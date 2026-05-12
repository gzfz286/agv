param(
    [string]$Target    = "ok@192.168.4.26",
    [string]$ZipPath   = ".\agv_ws_P1.zip",
    [string]$RemoteDir = "agv_ws",
    [switch]$NoDeps,
    [switch]$Clean,
    [switch]$Systemd,
    [switch]$NoBuild,
    [switch]$SkipUpload
)
$ErrorActionPreference = "Stop"
function Info($m){Write-Host "==> $m" -ForegroundColor Cyan}
function OkMsg($m){Write-Host "OK  $m" -ForegroundColor Green}

if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    Write-Error "ssh not found. Install OpenSSH client."; exit 1
}
if (-not $SkipUpload -and -not (Test-Path $ZipPath)) {
    Write-Error "ZIP not found: $ZipPath"; exit 1
}
$ZipName = if ($SkipUpload) { "agv_ws_P1.zip" } else { Split-Path $ZipPath -Leaf }

Info "Testing SSH to $Target ..."
$null = ssh -o ConnectTimeout=5 $Target "echo ok 2>/dev/null"
if ($LASTEXITCODE -ne 0) { Write-Error "SSH unreachable"; exit 1 }
OkMsg "SSH OK"

if (-not $SkipUpload) {
    Info "Uploading $ZipName ..."
    scp $ZipPath "${Target}:~/"
    if ($LASTEXITCODE -ne 0) { Write-Error "scp failed"; exit 1 }
    OkMsg "Uploaded"
}

$flags = @()
if ($NoDeps)  { $flags += "--no-deps" }
if ($Clean)   { $flags += "--clean" }
if ($Systemd) { $flags += "--systemd" }
if ($NoBuild) { $flags += "--no-build" }
$flagStr = $flags -join " "

$remoteCmd = @"
set -e
mkdir -p ~/$RemoteDir
cd ~/$RemoteDir
unzip -oq ~/$ZipName
chmod +x remote_setup.sh scripts/*.sh 2>/dev/null || true
./remote_setup.sh $flagStr
"@

Info "Remote setup..."
ssh -t $Target $remoteCmd

if ($LASTEXITCODE -eq 0) {
    Write-Host ""; OkMsg "Done."
    Write-Host ""
    Write-Host "Launch the stack on the target:" -ForegroundColor Yellow
    Write-Host "  ssh $Target"
    Write-Host "  cd ~/$RemoteDir"
    Write-Host "  source /opt/ros/humble/setup.bash && source install/setup.bash"
    Write-Host "  ros2 launch agv_bringup agv_full.launch.py"
}
