# Optional. Creates a Desktop shortcut. AddToPath explicitly opts into changing user PATH.
[CmdletBinding()]
param([switch]$AddToPath)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$launcher = Join-Path $root 'Start-BezzBrainOS.cmd'
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) { throw 'Launcher missing.' }
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop 'BezzBrainOS.lnk'
if (Test-Path -LiteralPath $shortcutPath) { throw 'BezzBrainOS.lnk already exists; remove it yourself if you want to recreate it.' }
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $env:ComSpec
$shortcut.Arguments = '/d /c ""' + $launcher + '""'
$shortcut.WorkingDirectory = $root
$shortcut.Description = 'BezzBrainOS - Quota-First Personal Assistant'
$icon = Join-Path $root 'assets\brand\BEZZ.ico'
if (Test-Path -LiteralPath $icon -PathType Leaf) { $shortcut.IconLocation = $icon + ',0' }
$shortcut.Save()
Write-Host "Shortcut created: $shortcutPath"
if ($AddToPath) {
    $old = [Environment]::GetEnvironmentVariable('Path', 'User')
    $entries = @($old -split ';' | Where-Object { $_ -and $_.Trim() })
    if (-not ($entries | Where-Object { $_.TrimEnd('\') -ieq $root.TrimEnd('\') })) {
        $new = if ([string]::IsNullOrWhiteSpace($old)) { $root } else { $old.TrimEnd(';') + ';' + $root }
        [Environment]::SetEnvironmentVariable('Path', $new, 'User')
    }
    if (-not ($env:Path -split ';' | Where-Object { $_.TrimEnd('\') -ieq $root.TrimEnd('\') })) { $env:Path = $root + ';' + $env:Path }
    Write-Host 'User PATH updated. Open a new terminal if necessary, then type bezz.'
}
