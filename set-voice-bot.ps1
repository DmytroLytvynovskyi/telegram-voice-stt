param([Parameter(Mandatory=$true)][string]$Phone)
$ErrorActionPreference = 'Stop'
$first = Read-Host 'Your Telegram user ID'
$second = Read-Host 'Second Telegram user ID (optional, press Enter to skip)'
if ($first -notmatch '^[1-9][0-9]{0,15}$' -or ($second -and $second -notmatch '^[1-9][0-9]{0,15}$') -or $first -eq $second) {
    throw 'Enter distinct numeric Telegram user IDs'
}
$secret = Read-Host 'Telegram bot token from BotFather' -AsSecureString
try {
    $token = [Net.NetworkCredential]::new('', $secret).Password
    if ($token -notmatch '^[0-9]+:[A-Za-z0-9_-]+$') { throw 'Invalid token format' }
    $users = @([long]$first)
    if ($second) { $users += [long]$second }
    $json = @{ token = $token; users = $users } | ConvertTo-Json -Compress
    $json | ssh -o StrictHostKeyChecking=yes -o BatchMode=yes -p 8022 "homedroid@$Phone" 'umask 077; cd /data/user/0/dev.homedroid/files/alpine/root/voice-bot && test ! -e config.json && set -C && cat > config.tmp && test -s config.tmp && mv config.tmp config.json'
    if ($LASTEXITCODE -ne 0) { throw 'SSH transfer failed' }
    Write-Host 'Bot configured'
} finally {
    $secret.Dispose()
    Remove-Variable token,json -ErrorAction SilentlyContinue
}
