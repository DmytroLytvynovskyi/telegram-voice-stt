param([Parameter(Mandatory=$true)][string]$Phone)
$ErrorActionPreference = 'Stop'
$second = Read-Host 'Second Telegram user ID'
if ($second -notmatch '^[1-9][0-9]{0,15}$') { throw 'Invalid Telegram user ID' }
$second | ssh -o StrictHostKeyChecking=yes -o BatchMode=yes -p 8022 "homedroid@$Phone" 'umask 077; cd /data/user/0/dev.homedroid/files/alpine/root/voice-bot && test -s config.json && test ! -e second.id && set -C && cat > second.tmp && mv second.tmp second.id'
if ($LASTEXITCODE -ne 0) { throw 'Unable to add user' }
Write-Host 'Second user added'
