# Текст консолі пульта: порти, комп'ютер, відеокарта, стан сервісу моделей, журнали.
# Get-PrizmaReport повертає рядки @{ t = текст; c = колір }. Лише читає, нічого не запускає й не зупиняє.

function New-Line([string]$t, [string]$c = 'text') { @{ t = $t; c = $c } }
function New-Head([string]$t) { New-Line ''; New-Line ('── {0} {1}' -f $t, ('─' * [Math]::Max(2, 66 - $t.Length))) 'head' }
function Format-Size([double]$mb) { if ($mb -ge 1024) { '{0:N1} ГБ' -f ($mb / 1024) } else { '{0:N0} МБ' -f $mb } }
function Format-Bar([double]$pct, [int]$w = 20) {
    $n = [int][Math]::Round([Math]::Max(0, [Math]::Min(100, $pct)) / 100 * $w)
    ('█' * $n) + ('░' * ($w - $n))
}
function Get-Level([double]$pct) { if ($pct -ge 92) { 'bad' } elseif ($pct -ge 75) { 'warn' } else { 'text' } }

function Get-PrizmaReport([string]$StateFile = '') {
    # --- порти
    New-Line ('оновлено {0:HH:mm:ss}' -f (Get-Date)) 'dim'
    New-Head 'порти та процеси'
    $owners = @{}
    foreach ($it in @(@(8077, 'сервіс моделей'), @(5095, 'сайт (публічний)'), @(5093, 'сайт (локальний)'))) {
        $c = Get-NetTCPConnection -LocalPort $it[0] -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($c) {
            $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            $owners[[int]$c.OwningProcess] = $it[1]
            New-Line (':{0}  {1,-18} зайнятий  {2} (PID {3}), {4}' -f $it[0], $it[1], $p.ProcessName, $p.Id, (Format-Size ($p.WorkingSet64 / 1MB))) 'ok'
        } else { New-Line (':{0}  {1,-18} вільний' -f $it[0], $it[1]) 'dim' }
    }
    $t = Get-Process cloudflared -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($t) { New-Line ('       {0,-18} працює    PID {1}' -f 'тунель Cloudflare', $t.Id) 'ok' }
    else { New-Line ('       {0,-18} не запущений' -f 'тунель Cloudflare') 'dim' }

    # --- комп'ютер
    New-Head 'комп''ютер'
    $cpu = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction SilentlyContinue).PercentProcessorTime
    New-Line ('процесор  {0} {1,3} %' -f (Format-Bar $cpu), $cpu) (Get-Level $cpu)
    $os = Get-CimInstance Win32_OperatingSystem
    $total = $os.TotalVisibleMemorySize / 1KB; $used = $total - $os.FreePhysicalMemory / 1KB
    $pct = 100 * $used / $total
    New-Line ('пам''ять    {0} {1} з {2}' -f (Format-Bar $pct), (Format-Size $used), (Format-Size $total)) (Get-Level $pct)
    foreach ($d in @('C')) {
        $dr = Get-PSDrive $d
        $all = $dr.Used + $dr.Free; $dp = 100 * $dr.Used / $all
        New-Line ('диск {0}:   {1} вільно {2} з {3}' -f $d, (Format-Bar $dp), (Format-Size ($dr.Free / 1MB)), (Format-Size ($all / 1MB))) (Get-Level $dp)
    }
    New-Line 'найбільше пам''яті займають:' 'dim'
    Get-Process | Group-Object ProcessName | ForEach-Object {
        [pscustomobject]@{ n = $_.Name; c = $_.Count; mb = ($_.Group | Measure-Object WorkingSet64 -Sum).Sum / 1MB }
    } | Sort-Object mb -Descending | Select-Object -First 5 | ForEach-Object {
        New-Line ('  {0,-28} {1,10}  процесів: {2}' -f $_.n, (Format-Size $_.mb), $_.c)
    }

    # --- відеокарта
    New-Head 'відеокарта'
    $smi = $null
    try { $smi = & nvidia-smi '--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw' '--format=csv,noheader,nounits' 2>$null } catch {}
    if ($smi) {
        $n, $u, $mu, $mt, $temp, $pw = ("$smi" -split ',') | ForEach-Object { $_.Trim() }
        New-Line ('{0} · {1} °C · {2} Вт' -f $n, $temp, $pw)
        New-Line ('чип       {0} {1,3} %' -f (Format-Bar ([double]$u)), $u)
        $mp = 100 * [double]$mu / [double]$mt
        New-Line ('відеопам. {0} {1} з {2}' -f (Format-Bar $mp), (Format-Size ([double]$mu)), (Format-Size ([double]$mt))) (Get-Level $mp)
        try {
            $s = (Get-Counter '\GPU Process Memory(*)\Dedicated Usage', '\GPU Process Memory(*)\Shared Usage' -ErrorAction SilentlyContinue).CounterSamples |
                Where-Object CookedValue -gt 50MB
            $by = @{}
            foreach ($x in $s) {
                $id = [int](($x.InstanceName -split '_')[1])
                if (-not $by[$id]) { $by[$id] = @{ d = 0.0; s = 0.0 } }
                if ($x.Path -like '*dedicated*') { $by[$id].d += $x.CookedValue / 1MB } else { $by[$id].s += $x.CookedValue / 1MB }
            }
            New-Line ('  {0,-30} {1,12} {2,14}' -f 'процес', 'відеопам''ять', 'перелито в ОЗП') 'dim'
            $by.GetEnumerator() | Sort-Object { $_.Value.d } -Descending | Select-Object -First 5 | ForEach-Object {
                $name = if ($owners[$_.Key]) { $owners[$_.Key] } else { (Get-Process -Id $_.Key -ErrorAction SilentlyContinue).ProcessName }
                $lvl = if ($owners[$_.Key] -and $_.Value.s -gt 600) { 'bad' } else { 'text' }
                New-Line ('  {0,-30} {1,12} {2,14}' -f "$name ($($_.Key))", (Format-Size $_.Value.d), (Format-Size $_.Value.s)) $lvl
            }
        } catch {}
    } else { New-Line 'nvidia-smi недоступна' 'warn' }

    # --- сервіс моделей
    New-Head 'сервіс моделей'
    $st = $null
    try {
        if ($StateFile) { $st = Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json }
        elseif ($owners.Values -contains 'сервіс моделей') {
            $r = Invoke-WebRequest 'http://127.0.0.1:8077/admin/state' -UseBasicParsing -TimeoutSec 4
            $st = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
        }
    } catch {}
    if ($st) {
        $up = [int]$st.uptime_s
        New-Line ('працює {0} год {1} хв · пам''ять процесу {2} · потоків {3}' -f [Math]::Floor($up / 3600), [Math]::Floor($up % 3600 / 60),
            (Format-Size $st.process.rss_mb), $st.process.threads)
        $tg = 'Telegram  черга {0} · нових {1}' -f [int]$st.live.queue_total, [int]$st.live.total_new
        if ($st.live.analyzing) { $tg += " · розбирається $($st.live.analyzing)" }
        if ($st.control.live_paused) { New-Line "$tg · ПАУЗА" 'warn' } else { New-Line $tg }
        $web = if ($st.control.web_paused) { 'пауза' } elseif ($st.web.scoring) { "оцінювання $($st.web.scoring)" } elseif ($st.web.running) { 'збір (RSS)' } else { 'очікує' }
        New-Line "сайти     $web"
        New-Line ('переклад  {0} · заголовків {1}' -f $st.translate.stream.mode, [int]$st.translate.stream.titles)
        New-Line ('база      {0} · постів {1} · статей {2}' -f $st.db.file, $st.db.posts, $st.db.articles)
        if ($st.live.error) { New-Line "помилка   $($st.live.error)" 'bad' }
        New-Head 'журнал сервісу'
        @($st.log) | Where-Object { $_ } | Select-Object -Last 8 | ForEach-Object { New-Line $_ 'dim' }
    } elseif ($owners.Values -contains 'сервіс моделей') { New-Line 'запускається або не відповідає…' 'warn' }
    else { New-Line 'не запущений' 'dim' }

    # --- помилки з файлів журналів
    $errs = foreach ($f in 'models', 'web', 'tunnel') {
        $path = "C:\prizma\logs\$f.err.log"
        if (Test-Path $path) {
            Get-Content $path -Tail 200 -Encoding UTF8 -ErrorAction SilentlyContinue |
                Where-Object { $_ -match '(?i)\b(error|exception|traceback|fatal)\b|\bERR\b' } |
                Select-Object -Last 3 | ForEach-Object { "$f`: $_" }
        }
    }
    if ($errs) {
        New-Head 'останні помилки в журналах (можуть бути з минулих запусків)'
        $errs | ForEach-Object { New-Line $_ 'warn' }
    }
}
