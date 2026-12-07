# Obsidian QuickRead - autostart control (create / remove Startup shortcuts)
#
# 0.20.0 变更（用户规格：纯手动启动）：
#   - 默认**不再开机自启**任何辅助服务；全部由工作台顶栏「手动启动」触发。
#   - 本脚本保留，用于需要时的显式启用 / 一键禁用。
#
# 用法：
#   powershell -File scripts\enable_autostart.ps1            # 启用（创建 .lnk）
#   powershell -File scripts\enable_autostart.ps1 -Disable   # 禁用（删除 .lnk）
#   powershell -File scripts\enable_autostart.ps1 -Status    # 查看现状
#
# ASCII-only on purpose: Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI.
# Chinese .bat names are discovered via enumeration, never hardcoded.
#Requires -Version 5.1
param(
    [switch]$Disable,
    [switch]$Status
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$startup = [Environment]::GetFolderPath('Startup')
$shell = New-Object -ComObject WScript.Shell

$bats = @(Get-ChildItem -LiteralPath $ProjectRoot -Filter '*.bat' -File)

function Show-Status {
    Write-Host ("Startup folder: " + $startup)
    $existing = @(Get-ChildItem -LiteralPath $startup -Filter '*.lnk' -File -ErrorAction SilentlyContinue)
    if ($existing.Count -eq 0) {
        Write-Host "STATUS: autostart DISABLED (no shortcuts)."
    } else {
        Write-Host ("STATUS: autostart ENABLED (" + $existing.Count + " shortcuts):")
        foreach ($l in $existing) { Write-Host ("  - " + $l.Name) }
    }
}

if ($Status) { Show-Status; exit 0 }

if ($Disable) {
    $removed = 0
    foreach ($bat in $bats) {
        $lnkPath = Join-Path $startup ($bat.BaseName + '.lnk')
        if (Test-Path -LiteralPath $lnkPath) {
            Remove-Item -LiteralPath $lnkPath -Force
            $removed += 1
            Write-Host ("removed: " + $lnkPath)
        }
    }
    # Also clean any stale link left by older versions
    foreach ($name in @('start_services.lnk')) {
        $p = Join-Path $startup $name
        if (Test-Path -LiteralPath $p) {
            Remove-Item -LiteralPath $p -Force
            $removed += 1
            Write-Host ("removed: " + $p)
        }
    }
    Write-Host ("DONE: autostart disabled, " + $removed + " shortcut(s) removed.")
    exit 0
}

if ($bats.Count -eq 0) { throw 'no .bat launchers found in project root' }
$count = 0
foreach ($bat in $bats) {
    $lnkPath = Join-Path $startup ($bat.BaseName + '.lnk')
    $lnk = $shell.CreateShortcut($lnkPath)
    $lnk.TargetPath = $bat.FullName
    $lnk.WorkingDirectory = $ProjectRoot
    $lnk.WindowStyle = 7   # minimized
    $lnk.Save()
    $count += 1
    Write-Host ("created: " + $lnkPath)
}
Write-Host ("DONE: autostart enabled for " + $count + " services.")
