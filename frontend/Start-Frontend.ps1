[CmdletBinding()]
param(
    [ValidateSet('guest', 'developer', 'operator')]
    [string] $Role = 'guest'
)
$ErrorActionPreference = 'Stop'
$originalToken = $env:DEMO_AUTH_TOKEN
$originalRole = $env:AN_ROLE
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($env:AN_API_PORT -and $env:AN_API_PORT -ne '8000') { throw 'Local launcher requires the Compose API on port 8000.' }
    if ($Role -eq 'operator' -and (-not $env:LAB_PYTHON -or -not (Test-Path -LiteralPath $env:LAB_PYTHON -PathType Leaf))) {
        throw 'Operator mode needs LAB_PYTHON pointing to the test environment Python executable.'
    }
    if (-not $originalToken) {
        $entries = @(Get-Content -LiteralPath ../.env | Where-Object { $_ -match '^DEMO_AUTH_TOKEN=' })
        if ($entries.Count -ne 1) { throw 'Expected one demo authentication setting in the root .env.' }
        $env:DEMO_AUTH_TOKEN = $entries[0].Substring('DEMO_AUTH_TOKEN='.Length)
    }
    if ($env:DEMO_AUTH_TOKEN.Length -lt 24) { throw 'Demo authentication is not configured.' }
    $env:AN_ROLE = $Role
    if ($Role -eq 'operator') {
        node local-operator.mjs
    } else {
        npm run start
    }
    if ($LASTEXITCODE -ne 0) { throw 'Next.js failed to start. Run npm ci and npm run build in frontend first.' }
} finally {
    $env:DEMO_AUTH_TOKEN = $originalToken
    $env:AN_ROLE = $originalRole
    Pop-Location
}
