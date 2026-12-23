# Зупинка публічної «ПРИЗМИ»: тунель Cloudflare, сайт (:5095) і сервіс моделей (:8077).
# Спершу тунель — сайт одразу перестає бути доступним з інтернету, потім решта.
$ErrorActionPreference = 'SilentlyContinue'

function Stop-PortOwner([int]$port) {
    Get-NetTCPConnection -LocalPort $port -State Listen |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -gt 4 } |
        ForEach-Object { Stop-Process -Id $_ -Force }
}

Get-Process cloudflared | Stop-Process -Force
Stop-PortOwner 5095
Stop-PortOwner 8077
