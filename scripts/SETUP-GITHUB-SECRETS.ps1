$ErrorActionPreference = 'Stop'
$repository = 'mohammadchanel/rubika'
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$keystorePath = Join-Path $scriptRoot 'Rubika-Pro-Release.jks'
$credentialsPath = Join-Path $scriptRoot 'Rubika-Pro-Signing-Credentials.txt'

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw 'GitHub CLI is not installed. Install it with: winget install --id GitHub.cli -e'
}
if (-not (Test-Path $keystorePath)) {
    throw 'Rubika-Pro-Release.jks was not found beside this script.'
}
if (-not (Test-Path $credentialsPath)) {
    throw 'Rubika-Pro-Signing-Credentials.txt was not found beside this script.'
}

& gh auth status --hostname github.com
if ($LASTEXITCODE -ne 0) {
    throw 'Sign in first with: gh auth login --hostname github.com --web'
}

$credentials = Get-Content -Raw -Path $credentialsPath
$storeMatch = [regex]::Match($credentials, '(?m)^Keystore password: (.+)$')
$keyMatch = [regex]::Match($credentials, '(?m)^Key password: (.+)$')
if (-not $storeMatch.Success -or -not $keyMatch.Success) {
    throw 'Signing passwords were not found in the credentials file.'
}
$storePassword = $storeMatch.Groups[1].Value.Trim()
$keyPassword = $keyMatch.Groups[1].Value.Trim()
$encoded = [Convert]::ToBase64String([IO.File]::ReadAllBytes($keystorePath))

$encoded | & gh secret set RUBIKA_PRO_KEYSTORE_BASE64 --repo $repository
if ($LASTEXITCODE -ne 0) { throw 'Failed to register RUBIKA_PRO_KEYSTORE_BASE64.' }
& gh secret set RUBIKA_PRO_KEYSTORE_PASSWORD --body $storePassword --repo $repository
if ($LASTEXITCODE -ne 0) { throw 'Failed to register RUBIKA_PRO_KEYSTORE_PASSWORD.' }
& gh secret set RUBIKA_PRO_KEY_PASSWORD --body $keyPassword --repo $repository
if ($LASTEXITCODE -ne 0) { throw 'Failed to register RUBIKA_PRO_KEY_PASSWORD.' }

Write-Host 'Signing secrets were registered. Do not upload the keystore or credentials file to the repository.'
