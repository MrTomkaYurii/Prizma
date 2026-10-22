# Монітор фонових задач ПРИЗМИ: бекап і нічна переоцінка статей. Ctrl+C — закрити (задачі не зупиняються).
$backupLog = "C:\Users\SADGOR~1\AppData\Local\Temp\claude\C--Prizma-main\7ce92459-1a54-4a2d-9543-126ad5561ae4\tasks\bkzt9djv2.output"
$nightLog  = "C:\prizma\cache\night_articles.log"
$backupDir = "C:\prizma_backup"
while ($true) {
    Clear-Host
    Write-Host ("ПРИЗМА · фонові задачі · " + (Get-Date -Format "HH:mm:ss")) -ForegroundColor Yellow
    Write-Host ""
    Write-Host "=== 1. Бекап у C:\prizma_backup ===" -ForegroundColor Cyan
    if (Test-Path $backupDir) {
        $sz = (Get-ChildItem $backupDir -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
        Write-Host ("  записано: {0:N2} ГБ із ≈ 8 ГБ" -f ($sz / 1GB))
    }
    if (Test-Path $backupLog) { Get-Content $backupLog -Tail 8 -Encoding UTF8 | Where-Object { $_ -notmatch "warn" } | ForEach-Object { "  " + $_ } }
    Write-Host ""
    Write-Host "=== 2. Переоцінка статей новою моделлю -> app_v8 ===" -ForegroundColor Cyan
    if (Test-Path $nightLog) {
        $last = Get-Content $nightLog -Tail 40 -Encoding UTF8 | Where-Object { $_ -match "статей|готово|завершено|Готово|Error|error" } | Select-Object -Last 4
        $last | ForEach-Object { "  " + $_ }
    }
    $gpu = & nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu --format=csv,noheader 2>$null
    Write-Host ""
    Write-Host ("Відеокарта: " + $gpu) -ForegroundColor DarkGray
    Write-Host "Оновлення кожні 5 с · Ctrl+C — закрити монітор (задачі працюють далі)" -ForegroundColor DarkGray
    Start-Sleep -Seconds 5
}
