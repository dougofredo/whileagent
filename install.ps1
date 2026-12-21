# WhileAgent installer for Windows: finds your coding agents and connects each one.
#
#   irm https://whileagent.app/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://whileagent.app/install.ps1))) cursor codex    # only these agents
#   powershell -ExecutionPolicy Bypass -File install.ps1                              # from a clone
#
# Run it again to update WhileAgent. To remove it:
#   irm https://whileagent.app/uninstall.ps1 | iex
#
# Claude Code  -> installed as a Claude Code plugin (claude plugin install)
# Cursor       -> entries added to ~\.cursor\hooks.json (yours are kept, backup saved)
# Codex        -> entries added to ~\.codex\hooks.json  (yours are kept, backup saved)
# Copilot CLI  -> its own file, ~\.copilot\hooks\whileagent.json              (beta)
# Factory Droid-> entries added to ~\.factory\hooks.json or settings.json      (beta)
# Antigravity  -> a "whileagent" block in ~\.gemini\config\hooks.json           (beta)
#
# Everything is in a function called on the last line, so a half-downloaded script does nothing.

function Install-WhileAgent {
    param([string[]]$Want, [string]$Here)

    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'          # Windows PowerShell downloads are slow with a progress bar
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'

    $Repo  = if ($env:WHILEAGENT_REPO) { $env:WHILEAGENT_REPO } else { 'https://github.com/dougofredo/whileagent' }
    $Channel = if ($env:WHILEAGENT_CHANNEL) { $env:WHILEAGENT_CHANNEL } else { 'release' }   # or 'main': the latest commit
    $State = Join-Path $HOME '.whileagent'
    $Bin   = Join-Path $HOME '.local\bin'
    $LA    = $env:LOCALAPPDATA

    function Say([string]$t)  { Write-Host "  $t" }
    function Head([string]$t) { Write-Host ''; Write-Host $t -ForegroundColor Cyan }
    function Has([string]$name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
    function Quiet([string]$exe, [string[]]$a) {      # run a program, hide its output, $true if it succeeded
        $ErrorActionPreference = 'Continue'             # a warning on stderr is not a failure: the exit code says
        try { & $exe @a *> $null; return ($LASTEXITCODE -eq 0) } catch { return $false }
    }

    # ------------------------------------------------------------ where the code is
    if ($Here -and (Test-Path (Join-Path $Here 'plugin\.claude-plugin\plugin.json'))) {
        $Src = $Here                                    # running from a clone
    } else {
        $Src = Join-Path $State 'src'                   # piped from irm: fetch a copy
    }

    # ------------------------------------------------------------ which agents
    $codexHome   = if ($env:CODEX_HOME)   { $env:CODEX_HOME }   else { Join-Path $HOME '.codex' }
    $copilotHome = if ($env:COPILOT_HOME) { $env:COPILOT_HOME } else { Join-Path $HOME '.copilot' }
    $found = [ordered]@{
        claude      = (Has 'claude')
        cursor      = (Test-Path (Join-Path $HOME '.cursor')) -or (Test-Path "$LA\Programs\cursor") -or (Has 'cursor-agent')
        codex       = (Test-Path $codexHome) -or (Has 'codex')
        copilot     = (Test-Path $copilotHome) -or (Has 'copilot')
        droid       = (Test-Path (Join-Path $HOME '.factory')) -or (Has 'droid')
        antigravity = (Test-Path (Join-Path $HOME '.gemini\config')) -or (Test-Path "$LA\Programs\Antigravity") -or (Has 'agy')
    }
    $Want = @($Want | Where-Object { $_ } | ForEach-Object { $_.ToLower() })
    foreach ($a in $Want) {
        if (-not $found.Contains($a)) { Write-Host "unknown agent: $a (claude cursor codex copilot droid antigravity)"; return }
    }
    if ($Want.Count -eq 0) { $Want = @($found.Keys | Where-Object { $found[$_] }) }

    Head 'Installing WhileAgent'
    if ($Want.Count -eq 0) {
        Say 'No supported agent found (Claude Code, Cursor, Codex, Copilot CLI, Droid, Antigravity).'
        Say 'Install one, or name it: & ([scriptblock]::Create((irm https://whileagent.app/install.ps1))) cursor'
        return
    }
    Say ('agents: ' + ($Want -join ' '))

    # ------------------------------------------------------------ uv (runs the app and its Python packages)
    function Find-Uv {
        $c = Get-Command uv -ErrorAction SilentlyContinue
        if ($c) { return $c.Source }
        foreach ($p in @("$Bin\uv.exe", "$LA\uv\bin\uv.exe", "$HOME\.cargo\bin\uv.exe")) { if (Test-Path $p) { return $p } }
        return $null
    }
    $uv = Find-Uv
    if (-not $uv) {
        Say 'installing uv (the Python runner WhileAgent uses, from astral.sh)...'
        & powershell -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex' *> $null
        $uv = Find-Uv
        if (-not $uv) { Say 'uv install failed: see https://docs.astral.sh/uv/'; return }
    }
    $uvDir = Split-Path $uv
    if (-not (($env:Path -split ';') -contains $uvDir)) { $env:Path = "$uvDir;$env:Path" }

    # ------------------------------------------------------------ Python (runs the hooks and these scripts)
    function Find-Python {
        $ErrorActionPreference = 'Continue'
        foreach ($c in @('py -3', 'python', 'python3')) {
            $parts = $c -split ' '; $exe = $parts[0]; $rest = @($parts | Select-Object -Skip 1)
            if (-not (Has $exe)) { continue }
            try { $out = & $exe @rest -c 'import sys; print(sys.executable)' 2> $null } catch { continue }
            if ($LASTEXITCODE -eq 0 -and $out) { return ([string]($out | Select-Object -Last 1)).Trim() }
        }
        return $null                                     # (the Microsoft Store "python" stub fails here)
    }
    $py = Find-Python
    if (-not $py) {
        Say 'installing Python 3.12 (through uv)...'
        Quiet $uv @('python', 'install', '3.12') | Out-Null
        $ErrorActionPreference = 'Continue'
        try { $py = ([string](& $uv python find 3.12 2> $null)).Trim() } catch { $py = $null }
        $ErrorActionPreference = 'Stop'
        if (-not $py -or -not (Test-Path $py)) { Say 'Python install failed: install Python 3 from python.org and run this again.'; return }
    }

    # ------------------------------------------------------------ get the code
    if ($Src -eq (Join-Path $State 'src')) {
        New-Item -ItemType Directory -Force $State | Out-Null
        $ctlInSrc = Join-Path $Src 'plugin\scripts\ctl.py'
        if (Test-Path $ctlInSrc) {
            Say "updating $Src"
            $env:WHILEAGENT_COMMAND = 'whileagent'      # so a failed update reports it
            & $py $ctlInSrc update
            if ($LASTEXITCODE -ne 0) { Say 'update failed (see above); continuing with the copy you have' }
            Remove-Item Env:WHILEAGENT_COMMAND
        } else {
          # The newest release (installed copies follow releases), or the latest commit if there's none.
          $Tag = $null
          if ($Channel -eq 'release') {
              try {
                  $slug = $Repo.TrimEnd('/') -replace '^https://github.com/', ''
                  $Tag = (Invoke-RestMethod -UseBasicParsing -Headers @{ 'User-Agent' = 'whileagent' } -Uri "https://api.github.com/repos/$slug/releases/latest").tag_name
              } catch { $Tag = $null }
          }
          # A leftover folder without WhileAgent in it (e.g. half-deleted): it has to go first.
          if (Test-Path $Src) { Remove-Item -Recurse -Force $Src }
          if (Has 'git') {
            $label = if ($Tag) { "WhileAgent $Tag" } else { 'WhileAgent' }
            Say "downloading $label to $Src (git)"
            $ErrorActionPreference = 'Continue'
            if ($Tag) { & git clone --quiet --depth 1 --branch $Tag $Repo $Src } else { & git clone --quiet --depth 1 $Repo $Src }
            $ok = ($LASTEXITCODE -eq 0)
            $ErrorActionPreference = 'Stop'
            if (-not $ok) { Say "git clone of $Repo failed (see above)"; return }
          } else {
            $ref = if ($Tag) { "tags/$Tag" } else { 'heads/main' }
            Say "downloading WhileAgent $(if ($Tag) { $Tag } else { '' }) to $Src"
            $tmp = Join-Path $State ('download-' + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory -Force $tmp | Out-Null
            try {
                $zip = Join-Path $tmp 'whileagent.zip'
                Invoke-WebRequest -UseBasicParsing -Uri "$Repo/archive/refs/$ref.zip" -OutFile $zip
                Expand-Archive -Path $zip -DestinationPath $tmp -Force
                $top = Get-ChildItem $tmp -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'plugin\scripts\ctl.py') } | Select-Object -First 1
                if (-not $top) { Say 'the download did not contain WhileAgent'; return }
                $first = if ($Tag) { $Tag } else { 'main' }
                [IO.File]::WriteAllText((Join-Path $top.FullName '.whileagent-download'), "$first`n$Repo/archive/refs/$ref.zip`n")
                Move-Item $top.FullName $Src
            } finally {
                Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
            }
          }
        }
    }

    Say 'preparing the app (first time takes a few seconds)...'
    if (-not (Quiet $uv @('sync', '--quiet', '--project', (Join-Path $Src 'plugin\app')))) {
        Say "could not prepare the app: run  uv sync --project `"$Src\plugin\app`"  to see why"; return
    }

    # ------------------------------------------------------------ connect agents
    if ($Want -contains 'claude') {
        if (Has 'claude') {
            if (-not (Quiet 'claude' @('plugin', 'marketplace', 'add', $Src))) {
                Quiet 'claude' @('plugin', 'marketplace', 'update', 'whileagent') | Out-Null
            }
            if (Quiet 'claude' @('plugin', 'install', 'whileagent@whileagent')) {
                Say 'Claude Code: plugin installed (new sessions pick it up)'
            } else {
                Say 'Claude Code: could not install automatically. In Claude run: /plugin install whileagent@whileagent'
            }
        } else {
            Say "Claude Code: 'claude' command not found, skipped"
        }
    }
    $others = @($Want | Where-Object { $_ -ne 'claude' })
    if ($others.Count -gt 0) {
        & $py (Join-Path $Src 'plugin\scripts\setup_hooks.py') install @others
    }

    # ------------------------------------------------------------ the whileagent command
    & $py (Join-Path $Src 'plugin\scripts\ctl.py') install-command
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    $userPath = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
    $entries = @($userPath -split ';' | Where-Object { $_ })
    if (-not ($entries -contains $Bin) -and -not ($entries -contains '%USERPROFILE%\.local\bin')) {
        $key.SetValue('Path', (($entries + $Bin) -join ';'), [Microsoft.Win32.RegistryValueKind]::ExpandString)
        # Tell Windows the environment changed, so new terminals see it (setting any variable broadcasts that).
        [Environment]::SetEnvironmentVariable('WHILEAGENT_PATH_REFRESH', '1', 'User')
        [Environment]::SetEnvironmentVariable('WHILEAGENT_PATH_REFRESH', $null, 'User')
        Say "added $Bin to your PATH (new terminals)"
    }
    $key.Close()
    if (-not (($env:Path -split ';') -contains $Bin)) { $env:Path = "$env:Path;$Bin" }

    Head 'Done'
    if ($Want -contains 'cursor')      { Say 'Cursor: restart Cursor once so it loads the hooks.' }
    if ($Want -contains 'codex')       { Say 'Codex: approve the WhileAgent hooks once (app: Settings > Hooks; CLI: /hooks).' }
    if ($Want -contains 'copilot')     { Say 'Copilot CLI: restart it once so it loads the hooks.' }
    if ($Want -contains 'droid')       { Say 'Droid: picks up the hooks by itself (check with /hooks).' }
    if ($Want -contains 'antigravity') { Say 'Antigravity: start a new conversation.' }
    Say 'WhileAgent opens by itself when an agent works for more than 5 seconds.'
    Say "Home screen any time: http://127.0.0.1:8777  -  settings: $State\config.json"
    Say 'Manage it with the whileagent command (new terminal): whileagent help, whileagent update, whileagent uninstall'
}

Install-WhileAgent -Want @($args) -Here $PSScriptRoot
