# roBa の uf2 を焼く。XIAO-SENSE（UF2 ブートローダのドライブ）が出るのを待ち、出たら uf2 をコピーする。
# 使い方:  .\roba_flash.ps1 -Side R [-Uf2Dir out\actions] [-WaitSec 600]
#          リセットを 2 回押してドライブが出れば自動でコピーし、ドライブが消えるまで待って終わる。
param(
    [ValidateSet('L','R')] [string]$Side,
    [string]$Uf2Dir = "$PSScriptRoot\out\actions",
    [int]$WaitSec = 600
)
$ErrorActionPreference = 'Stop'
$uf2 = Join-Path $Uf2Dir "roBa_$Side-seeeduino_xiao_ble-zmk.uf2"
if (-not (Test-Path $uf2)) { throw "uf2 が無い: $uf2" }
Write-Host ("焼く物: {0}  {1} KB  更新 {2}" -f $uf2, [math]::Round((Get-Item $uf2).Length/1KB), (Get-Item $uf2).LastWriteTime)
Write-Host "XIAO-SENSE のドライブを待っています（最大 $WaitSec 秒）。Xiao のリセットを素早く 2 回押してください。"

function Find-Uf2Drive {
    Get-Volume -ErrorAction SilentlyContinue | Where-Object { $_.FileSystemLabel -match 'XIAO|SENSE|UF2|BOOT' -and $_.DriveLetter } |
        Where-Object { Test-Path ("{0}:\INFO_UF2.TXT" -f $_.DriveLetter) } | Select-Object -First 1
}

$t0 = Get-Date
$vol = $null
while (-not $vol -and ((Get-Date) - $t0).TotalSeconds -lt $WaitSec) {
    $vol = Find-Uf2Drive
    if (-not $vol) { Start-Sleep -Milliseconds 500 }
}
if (-not $vol) { Write-Host "ドライブが出ませんでした（時間切れ）。"; exit 2 }
$drive = "{0}:\" -f $vol.DriveLetter
$info = Get-Content (Join-Path $drive 'INFO_UF2.TXT') -Raw
Write-Host "ドライブ: $drive  ラベル: $($vol.FileSystemLabel)"
Write-Host $info.Trim()
if ($info -notmatch 'nRF52840|XIAO|Seeed|Adafruit') { Write-Host "想定外のブートローダなので焼きません。"; exit 3 }

Copy-Item $uf2 (Join-Path $drive 'CURRENT.UF2') -Force
Write-Host "コピーした。再起動を待っています..."
$t1 = Get-Date
while ((Test-Path $drive) -and ((Get-Date) - $t1).TotalSeconds -lt 30) { Start-Sleep -Milliseconds 500 }
if (Test-Path $drive) { Write-Host "ドライブがまだ残っている（コピー失敗の可能性）。"; exit 4 }
Write-Host ("焼けた: {0} 側  {1:HH:mm:ss}" -f $Side, (Get-Date))
