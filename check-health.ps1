# Run from PowerShell after starting Vite and FastAPI.
$ErrorActionPreference = 'Stop'
$urls = @(
    'http://127.0.0.1:5173/'
    'http://127.0.0.1:8000/api/health'
    'http://127.0.0.1:5173/api/health'
)
$failed = $false
foreach ($url in $urls) {
    try {
        $response = Invoke-WebRequest -Uri $url -TimeoutSec 5 -UseBasicParsing
        if ($response.StatusCode -ne 200) { throw "HTTP $($response.StatusCode)" }
        if ($url.EndsWith('/api/health')) {
            $data = $response.Content | ConvertFrom-Json
            if ($data.status -cne 'ok') { throw 'Expected status=ok' }
        } elseif ($response.Content -notmatch 'id="app"') {
            throw 'Vue root element missing'
        }
        Write-Output "[PASS] HTTP 200 $url"
    } catch {
        $failed = $true
        Write-Output "[FAIL] $url $($_.Exception.Message)"
    }
}
if ($failed) { throw 'Health check failed.' }
