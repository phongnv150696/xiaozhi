param(
    [int]$Port = 8001
)

$repoRoot = $PSScriptRoot
$sdkConfigPath = Join-Path $repoRoot "xiaozhi-esp32-main\sdkconfig"
$sdkConfigOldPath = Join-Path $repoRoot "xiaozhi-esp32-main\sdkconfig.old"
$localCloudflared = Join-Path $repoRoot "tools\cloudflared.exe"

if (Test-Path $localCloudflared) {
    $cloudflaredCmd = $localCloudflared
} else {
    $cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cloudflared) {
        $cloudflaredCmd = $cloudflared.Source
    }
}

if (-not $cloudflaredCmd) {
    Write-Error "cloudflared was not found. Expected tools\cloudflared.exe in the repo or cloudflared in PATH."
    exit 1
}

Write-Host "Starting Cloudflare Tunnel for http://localhost:$Port ..."
Write-Host "When cloudflared prints a public URL, the script will write it into sdkconfig as wss://<domain>/xiaozhi/v1/"

$publicUrl = $null
$updated = $false

& $cloudflaredCmd tunnel --url "http://localhost:$Port" 2>&1 | ForEach-Object {
    $line = $_.ToString()
    Write-Host $line

    if (-not $publicUrl) {
        if ($line -match 'https://[^\s"]*trycloudflare\.com[^\s"]*') {
            $publicUrl = $Matches[0]
        }
    }

    if ($publicUrl -and -not $updated) {
        $wssUrl = $publicUrl -replace '^https://', 'wss://'
        $wssUrl = $wssUrl.TrimEnd('/')
        $wssUrl = "$wssUrl/xiaozhi/v1/"

        if (Test-Path $sdkConfigPath) {
            (Get-Content $sdkConfigPath) -replace 'CONFIG_LOCAL_SERVER_URL="[^"]*"', "CONFIG_LOCAL_SERVER_URL=`"$wssUrl`"" | Set-Content $sdkConfigPath
        }

        if (Test-Path $sdkConfigOldPath) {
            (Get-Content $sdkConfigOldPath) -replace 'CONFIG_LOCAL_SERVER_URL="[^"]*"', "CONFIG_LOCAL_SERVER_URL=`"$wssUrl`"" | Set-Content $sdkConfigOldPath
        }

        Write-Host "Updated firmware config to: $wssUrl"
        $updated = $true
    }
}
