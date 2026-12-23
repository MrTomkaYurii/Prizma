# Запуск публічної «ПРИЗМИ» на цьому комп'ютері: сервіс моделей (:8077), сайт (:5095), тунель Cloudflare
# (https://prizma-news.pp.ua). Кожну частину запускає лише тоді, коли вона ще не працює. Журнали — C:\prizma\logs.
$ErrorActionPreference = 'Continue'
$logs = 'C:\prizma\logs'
New-Item -ItemType Directory -Force $logs | Out-Null

function Test-Port([int]$port) {
    $null -ne (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

# 1. Сервіс моделей: збір Telegram і сайтів, моделі, запис у базу
if (-not (Test-Port 8077)) {
    Start-Process -FilePath 'C:\prizma\.venv\Scripts\python.exe' `
        -ArgumentList 'research/08_app/run_service.py', '--port', '8077', '--interval', '300' `
        -WorkingDirectory (Split-Path $PSScriptRoot -Parent) -WindowStyle Hidden `
        -RedirectStandardOutput "$logs\models.out.log" -RedirectStandardError "$logs\models.err.log"
}

# 2. Сайт у публічному режимі (без чорнеткового входу) з опублікованої збірки
if (-not (Test-Port 5095)) {
    $env:PRIZMA_PUBLIC = '1'
    $env:ASPNETCORE_ENVIRONMENT = 'Production'
    Start-Process -FilePath 'dotnet' -ArgumentList 'Prizma.Web.dll', '--urls', 'http://127.0.0.1:5095' `
        -WorkingDirectory 'C:\prizma\app_public' -WindowStyle Hidden `
        -RedirectStandardOutput "$logs\web.out.log" -RedirectStandardError "$logs\web.err.log"
}

# 3. Постійний тунель prizma -> https://prizma-news.pp.ua
if (-not (Get-Process cloudflared -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath 'C:\Program Files (x86)\cloudflared\cloudflared.exe' `
        -ArgumentList 'tunnel', '--no-autoupdate', 'run', 'prizma' -WindowStyle Hidden `
        -RedirectStandardOutput "$logs\tunnel.out.log" -RedirectStandardError "$logs\tunnel.err.log"
}
