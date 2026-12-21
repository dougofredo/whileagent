# WhileAgent uninstaller for Windows: removes WhileAgent from every agent and from this computer.
#
#   irm https://whileagent.app/uninstall.ps1 | iex
#   & ([scriptblock]::Create((irm https://whileagent.app/uninstall.ps1))) --purge   # also delete your progress
#   powershell -ExecutionPolicy Bypass -File uninstall.ps1 [--purge]                  # from a clone
#
# Stops the app, removes the Claude Code plugin, and takes WhileAgent's entries out of each agent's hooks
# file. A file you haven't changed since installing is put back byte for byte; a file WhileAgent created is
# deleted; your own changes are always kept. uv and Python are left alone (other tools use them).

function Uninstall-WhileAgent {
    param([bool]$Purge, [string]$Here)

    $ErrorActionPreference = 'Continue'
    $env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
    $State = Join-Path $HOME '.whileagent'
    function Say([string]$t)  { Write-Host "  $t" }
    function Head([string]$t) { Write-Host ''; Write-Host $t -ForegroundColor Cyan }

    # The installed copy: this clone, the one the installer fetched, or wherever the plugin lives.
    $places = @()
    if ($Here) { $places += (Join-Path $Here 'plugin') }
    $places += (Join-Path $State 'src\plugin')
    $rootFile = Join-Path $State 'root'
    if (Test-Path $rootFile) { $places += ([string](Get-Content $rootFile -Raw)).Trim() }
    $ctl = $null
    foreach ($d in $places) {
        if ($d -and (Test-Path (Join-Path $d 'scripts\ctl.py'))) { $ctl = Join-Path $d 'scripts\ctl.py'; break }
    }

    # A Python to run it with (the whileagent command records the one the installer used).
    $py = $null
    $cmdFile = Join-Path $HOME '.local\bin\whileagent.cmd'
    foreach ($c in @('py -3', 'python', 'python3')) {
        $parts = $c -split ' '; $exe = $parts[0]; $rest = @($parts | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        try { $out = & $exe @rest -c 'import sys; print(sys.executable)' 2> $null } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $out) { $py = ([string]($out | Select-Object -Last 1)).Trim(); break }
    }
    if (-not $py -and (Test-Path $cmdFile)) {
        $m = Select-String -Path $cmdFile -Pattern '^"([^"]+)" "' | Select-Object -First 1
        if ($m) { $py = $m.Matches[0].Groups[1].Value }
    }

    if (-not $ctl -or -not $py) {
        Head 'WhileAgent is not installed'
        if ((Test-Path $cmdFile) -and (Select-String -Path $cmdFile -Pattern "made by WhileAgent's installer" -Quiet)) {
            Remove-Item $cmdFile -Force; Say "removed the leftover whileagent command ($cmdFile)"
        }
        if ((Test-Path $State) -and $Purge) {
            Remove-Item -Recurse -Force $State; Say "deleted $State (your saved settings and progress)"
        } elseif (Test-Path $State) {
            Say "your saved settings and progress are still in $State; run again with --purge to delete them"
        }
        if ($ctl -and -not $py) { Say 'Python was not found, so the agents'' hooks could not be removed automatically.' }
        return
    }

    $a = @('uninstall'); if ($Purge) { $a += '--purge' }
    & $py $ctl @a
    if ($Here -and $ctl -eq (Join-Path $Here 'plugin\scripts\ctl.py')) {
        Say "The WhileAgent folder you ran this from ($Here) was not deleted."
    }
}

Uninstall-WhileAgent -Purge (@($args) -contains '--purge' -or @($args) -contains '-purge') -Here $PSScriptRoot
