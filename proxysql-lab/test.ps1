$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Set-Location $PSScriptRoot
function Test-LabQuery($sql, $expected, $reject = $false) {
    $out = ($sql | docker compose exec -T client psql -X -w -At -v ON_ERROR_STOP=1 2>&1 | Out-String).Trim()
    if (($LASTEXITCODE -ne 0) -ne $reject -or $out -notmatch $expected) {
        throw "Unexpected result for $sql -> $out"
    }
    Write-Host "PASS $expected"
}
docker compose up -d client
if ($LASTEXITCODE) { throw 'Cannot start test client' }
try {
    $tag = [guid]::NewGuid().ToString('N')
    Test-LabQuery "SELECT current_user, count(*) FROM demo /* $tag */;" '^lab_writer[|]200$'
    $failure = docker compose exec -T -e PGPASSWORD=wrong_lab_password client psql -X -w -c 'SELECT 1' 2>&1 | Out-String
    if (!$LASTEXITCODE -or $failure -notmatch 'password authentication failed|Access denied') { throw "Unexpected auth result: $failure" }
    Write-Host 'PASS invalid password rejected'
    Test-LabQuery 'DELETE FROM demo;' 'LAB_PROXY_BLOCK' $true
    Test-LabQuery 'DELETE FROM demo WHERE 1=1;' 'LAB_PROXY_BLOCK' $true
    Test-LabQuery 'TRUNCATE demo;' 'LAB_PROXY_BLOCK' $true
    Test-LabQuery 'UPDATE demo SET label = NULL;' 'LAB_PROXY_BLOCK' $true
    Test-LabQuery 'DELETE FROM demo WHERE id <= 101;' 'LAB_DB_LIMIT' $true
    Test-LabQuery 'BEGIN; DELETE FROM demo WHERE id <= 100; ROLLBACK;' 'DELETE 100'
    Test-LabQuery "BEGIN;`nDELETE FROM demo WHERE id = `$1`n\bind 1`n\g`nROLLBACK;" 'DELETE 1'
    Test-LabQuery 'SELECT count(*) FROM demo;' '^200$'
    $logged = $false
    for ($n=0; $n -lt 10; $n++) {
        $latest = Get-ChildItem logs/query.* | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        $entry = Get-Content $latest.FullName -Tail 100 | Where-Object { $_ -match $tag } | ConvertFrom-Json
        if ($entry.username -eq 'lab_writer' -and $entry.server -eq 'db:5432' -and $entry.client) {
            $logged = $true
            break
        }
        Start-Sleep -Milliseconds 300
    }
    if (!$logged) { throw 'No matching direct backend audit event' }
    Write-Host "PASS audit $($entry.username) $($entry.client) -> $($entry.server)"
} finally {
    docker compose rm -sf client
}
