param([int]$WatchPid)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$guard = [System.Threading.Mutex]::new($false,'Local\PhilTestEnable34')
if (-not $guard.WaitOne(0)) { exit 1 }
try {
    if ($WatchPid) {
        $worker = Get-Process -Id $WatchPid
        if ($worker.ProcessName -ne 'wsl') { exit 1 }
        $worker.WaitForExit()
        if ($worker.ExitCode -notin @(-1,-1073741510,137,143)) { exit $worker.ExitCode }
        Start-Sleep -Seconds 45
    }
    for ($i=0; $i -lt 5; $i++) {
        & wsl.exe -d Ubuntu -- bash -c 'umask 077; exec python3 -uB talon_seller_enable.py --apply >> ~/.config/talon-loadtest/philtest-enable.log 2>&1'
        $result = $LASTEXITCODE
        if ($result -notin @(-1,-1073741510,137,143)) { exit $result }
        Start-Sleep -Seconds 45
    }
} finally {
    $guard.ReleaseMutex()
    $guard.Dispose()
}
