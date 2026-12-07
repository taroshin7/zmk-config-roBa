# roBa のファームウェアを手元でビルドする（GitHub Actions の build-user-config と同じ形）。
# 使い方:  .\roba_build.ps1            → 左右を順にビルドし、out\ に uf2 を出す
#          .\roba_build.ps1 -Side R    → 右手だけ
#          .\roba_build.ps1 -Pristine  → 作り直し（設定ファイルを大きく変えた時）
# 構成: C:\Users\taro\zmk-ws が west の作業場（.west・zmk・zephyr・modules・zmk-pmw3610-driver・.venv・build）、
#       この設定リポジトリはその中の config、SDK は C:\Users\taro\zephyr-sdk-0.16.8。
param(
    [ValidateSet('L','R','both')] [string]$Side = 'both',
    [switch]$Pristine
)
# west は進みを stderr に出すので Stop にしない（Stop だと最初の stderr で例外になり、原因が見えない）
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot                       # 設定リポジトリ（= 作業場の config）
$ws   = Split-Path $root -Parent            # west の作業場
$env:ZEPHYR_SDK_INSTALL_DIR = 'C:\Users\taro\zephyr-sdk-0.16.8'
$env:ZEPHYR_TOOLCHAIN_VARIANT = 'zephyr'
$env:PATH = "$ws\.venv\Scripts;$env:PATH"
Set-Location $ws
# Zephyr の cmake パッケージの登録（初回だけ要る。毎回流しても害は無い）
& west zephyr-export 2>&1 | Out-Null

$rootSlash = $root -replace '\\','/'
$targets = @()
if ($Side -in @('R','both')) { $targets += @{ shield='roBa_R'; dir='build\right'; snippet='studio-rpc-usb-uart' } }
if ($Side -in @('L','both')) { $targets += @{ shield='roBa_L'; dir='build\left';  snippet='' } }

New-Item -ItemType Directory -Force -Path "$root\out" | Out-Null
$results = @()
# 作業場を動かした後に残った build\ は CMakeCache が旧パスを指し、-p でも失敗する → 場所が違えば消す
foreach ($t in $targets) {
    $cache = Join-Path $ws "$($t.dir)\CMakeCache.txt"
    if (Test-Path $cache) {
        $home_ = (Select-String -Path $cache -Pattern '^CMAKE_HOME_DIRECTORY.*=(.*)$' | Select-Object -First 1).Matches[0].Groups[1].Value
        $wsSlash = $ws -replace '\\','/'
        if ($home_ -and -not $home_.StartsWith($wsSlash, 'OrdinalIgnoreCase')) {
            Write-Host "古い build を消す（$home_ → $wsSlash）" -ForegroundColor Yellow
            Remove-Item -Recurse -Force (Join-Path $ws $t.dir)
        }
    }
}
foreach ($t in $targets) {
    $t0 = Get-Date
    $args = @('build', '-s', 'zmk/app', '-d', $t.dir, '-b', 'seeeduino_xiao_ble')
    if ($Pristine) { $args += '-p' }
    if ($t.snippet) { $args += @('-S', $t.snippet) }
    # boards/shields を持つ設定リポジトリは、ルート（zephyr/module.yml がある所）を外部モジュールとしても渡す
    $args += @('--', "-DSHIELD=$($t.shield)", "-DZMK_CONFIG=$rootSlash/config", "-DZMK_EXTRA_MODULES=$rootSlash")
    Write-Host "=== west $($args -join ' ')" -ForegroundColor Cyan
    $log = Join-Path $root "out\build_$($t.shield).log"
    & west @args 2>&1 | Tee-Object -FilePath $log | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "--- 記録の最後 ($log) ---"; Get-Content $log | Select-Object -Last 30; throw "ビルド失敗: $($t.shield)" }
    $uf2 = Join-Path $ws "$($t.dir)\zephyr\zmk.uf2"
    if (-not (Test-Path $uf2)) { throw "uf2 が無い: $uf2" }
    $dst = Join-Path $root "out\$($t.shield)-seeeduino_xiao_ble-zmk.uf2"
    Copy-Item $uf2 $dst -Force
    $results += [pscustomobject]@{ shield=$t.shield; uf2=$dst; KB=[math]::Round((Get-Item $dst).Length/1KB); sec=[math]::Round(((Get-Date)-$t0).TotalSeconds) }
}
$results | Format-Table -AutoSize
