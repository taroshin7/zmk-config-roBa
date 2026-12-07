# USB でつながっている Xiao BLE（ZMK の USB シリアル）を 1200bps で開いて閉じ、UF2 ブートローダへ入れる試し。
# Adafruit 系の nRF52 ブートローダは「1200bps で開く」をリセットの合図として受ける（Arduino IDE と同じ手）。
# 使い方:  .\roba_bootloader_touch.ps1 [-Port COM8]
# 注意: 動くとキーボードが一度切れる。ユーザーの「やっていい」の後にだけ流す。
param([string]$Port = 'COM8')
$ErrorActionPreference = 'Stop'
$before = Get-Volume -ErrorAction SilentlyContinue | Where-Object { $_.DriveLetter } | Select-Object -ExpandProperty DriveLetter
Write-Host "開く: $Port 1200bps"
$sp = New-Object System.IO.Ports.SerialPort $Port, 1200, 'None', 8, 'One'
$sp.DtrEnable = $true
$sp.RtsEnable = $true
$sp.Open()
Start-Sleep -Milliseconds 250
$sp.DtrEnable = $false
$sp.Close()
Write-Host "閉じた。ブートローダのドライブを待つ（最大 15 秒）..."
$t0 = Get-Date
$found = $null
while (-not $found -and ((Get-Date) - $t0).TotalSeconds -lt 15) {
    Start-Sleep -Milliseconds 500
    $found = Get-Volume -ErrorAction SilentlyContinue | Where-Object { $_.DriveLetter -and ($_.DriveLetter -notin $before) -and (Test-Path ("{0}:\INFO_UF2.TXT" -f $_.DriveLetter)) } | Select-Object -First 1
}
if ($found) { Write-Host ("ブートローダに入った: {0}:  {1}" -f $found.DriveLetter, $found.FileSystemLabel); exit 0 }
Write-Host "ドライブは出なかった（この板のブートローダは 1200bps の合図を受けない）。リセット 2 回押しで入れてください。"
exit 2
