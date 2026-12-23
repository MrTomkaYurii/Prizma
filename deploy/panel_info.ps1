# Дані пульта: Get-PrizmaReport — рядки консолі (@{ s = @( @(текст, колір), … ) }), Get-PrizmaResources — шкали ліворуч.
# Джерела: /admin/state сервісу моделей; поки він не працює — журнал запуску й база (panel_db.py). Лише читає.

function Seg([string]$t, [string]$c = 'text') { , @($t, $c) }
function Line { @{ s = @($args) } }
function Head([string]$t, [string]$note = '') { Line; Line (Seg $t.ToUpper() 'head') (Seg "   $note" 'dim') }
function Short([string]$t, [int]$n = 78) { if ($t.Length -gt $n) { $t.Substring(0, $n - 1) + '…' } else { $t } }
function Num($v) { if ($null -eq $v) { '—' } else { '{0:N0}' -f [long]$v } }
function Pair([string]$l1, [string]$v1, [string]$l2 = '', [string]$v2 = '', [string]$c1 = 'text', [string]$c2 = 'text') {
    Line (Seg ('  {0,-17}' -f $l1) 'dim') (Seg ('{0,-22}' -f $v1) $c1) (Seg ('{0,-17}' -f $l2) 'dim') (Seg $v2 $c2)
}
function Time-Of($iso) {
    if (-not $iso) { return '—' }
    try {
        $d = [DateTimeOffset]::Parse([string]$iso, [Globalization.CultureInfo]::InvariantCulture, 'AssumeUniversal').ToLocalTime()
        if ($d.Date -eq (Get-Date).Date) { $d.ToString('HH:mm') } else { $d.ToString('dd.MM HH:mm') }
    } catch { [string]$iso }
}

function Get-DbInfo {
    if ($script:db -and ((Get-Date) - $script:dbAt).TotalSeconds -lt 60) { return $script:db }
    try {
        $out = & 'C:\Prizma\.venv\Scripts\python.exe' (Join-Path $script:here 'panel_db.py') 2>$null
        if ($out) { $script:db = "$out" | ConvertFrom-Json; $script:dbAt = Get-Date }
    } catch {}
    $script:db
}

function Get-LogFile {
    Get-Item 'C:\Prizma\logs\models.out.log', 'C:\Prizma\cache\logs\service.log' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
}

# Журнал без шуму: запити пульта прибрано, рядки сайтів — коротко
function Format-Log($lines) {
    foreach ($l in $lines) {
        if (-not $l -or -not $l.Trim() -or $l -match '"(GET|POST) /|^INFO:') { continue }
        if ($l -match '"site": "web:([^"]+)", "found": (\d+), "new": (\d+)') { "сайт $($Matches[1]): знайдено $($Matches[2]), нових $($Matches[3])" }
        else { $l -replace ", пульт \{.*$", '' }
    }
}

# Пам'ять ваг моделі з /admin/state: «2,6 відео», «1,1 відео + 5,5 ОЗП»
function Mem-Of($m) {
    if (-not $m) { return '' }
    $parts = @()
    if ($m.gpu -gt 0) { $parts += '{0:N1} відео' -f ($m.gpu / 1024) }
    if ($m.ram -gt 0) { $parts += '{0:N1} ОЗП' -f ($m.ram / 1024) }
    if ($parts) { ($parts -join ' + ') + ' ГБ' } else { '< 0,1 ГБ' }
}

function Get-PrizmaResources {
    $os = Get-CimInstance Win32_OperatingSystem
    $total = $os.TotalVisibleMemorySize / 1MB; $used = $total - $os.FreePhysicalMemory / 1MB
    $cpu = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction SilentlyContinue).PercentProcessorTime
    $r = @{ ram = @{ pct = 100 * $used / $total; text = '{0:N1} з {1:N1} ГБ' -f $used, $total }
            cpu = @{ pct = [double]$cpu; text = "$cpu %" }
            vram = @{ pct = 0; text = '—' }; gpu = @{ pct = 0; text = '—' } }
    try {
        $smi = & nvidia-smi '--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu' '--format=csv,noheader,nounits' 2>$null
        if ($smi) {
            $u, $mu, $mt, $temp = ("$smi" -split ',') | ForEach-Object { $_.Trim() }
            $r.vram = @{ pct = 100 * [double]$mu / [double]$mt; text = '{0:N1} з {1:N1} ГБ' -f ([double]$mu / 1024), ([double]$mt / 1024) }
            $r.gpu = @{ pct = [double]$u; text = "$u % · $([Math]::Round([double]::Parse($temp, [Globalization.CultureInfo]::InvariantCulture))) °C" }
        }
    } catch {}
    $r
}

function Get-PrizmaReport([string]$StateFile = '', [string]$Dir = $PSScriptRoot) {
    $script:here = $Dir
    $st = $null
    $listening = [bool](Get-NetTCPConnection -LocalPort 8077 -State Listen -ErrorAction SilentlyContinue)
    try {
        if ($StateFile) { $st = Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json }
        elseif ($listening) {
            $r = Invoke-WebRequest 'http://127.0.0.1:8077/admin/state' -UseBasicParsing -TimeoutSec 30
            $st = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
            $script:last = $st; $script:lastAt = Get-Date
        }
    } catch {}
    $proc = if (-not $st) {
        Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object CommandLine -match 'run_service' |
            Sort-Object CreationDate | Select-Object -First 1
    }
    $log = Get-LogFile
    $logLines = if ($log) { @(Get-Content -LiteralPath $log.FullName -Tail 600 -Encoding UTF8 -ErrorAction SilentlyContinue) } else { @() }
    # порт слухає й у журналі є «готовий», але відповіді немає — сервіс перевантажений, а не вантажиться
    $slow = -not $st -and $listening -and [bool]($logLines -match '\[сервіс\] готовий|/admin/state')
    if ($slow -and $script:last -and ((Get-Date) - $script:lastAt).TotalMinutes -lt 3) { $st = $script:last; $slow = $false }
    $loading = -not $st -and -not $slow -and ($proc -or $listening)
    $script:loading = [bool]$loading
    $db = Get-DbInfo

    $mode = if ($st) { @('ПРАЦЮЄ', 'ok') } elseif ($slow) { @('ПРАЦЮЄ, ВІДПОВІДАЄ ПОВІЛЬНО', 'warn') } elseif ($loading) { @('ЗАВАНТАЖУЄТЬСЯ', 'warn') } else { @('ЗУПИНЕНО', 'bad') }
    $since = if ($st) { 'сервіс працює {0} год {1} хв' -f [Math]::Floor($st.uptime_s / 3600), [Math]::Floor($st.uptime_s % 3600 / 60) }
             elseif ($slow) { 'комп''ютер перевантажений' }
             elseif ($proc) { 'запуск триває {0:N0} с' -f ((Get-Date) - $proc.CreationDate).TotalSeconds } else { 'натисніть «Запустити»' }
    Line (Seg 'СЕРВІС МОДЕЛЕЙ  ' 'title') (Seg $mode[0] $mode[1]) (Seg "   $since · оновлено $(Get-Date -Format HH:mm:ss)" 'dim')

    $svc = Get-Process python -ErrorAction SilentlyContinue | Sort-Object PrivateMemorySize64 | Select-Object -Last 1
    $os = Get-CimInstance Win32_OperatingSystem
    if (($proc -or $listening) -and $os.FreePhysicalMemory / $os.TotalVisibleMemorySize -lt 0.08) {
        Line (Seg ('⚠ Оперативна пам''ять майже вся зайнята; сервіс моделей займає {0:N0} ГБ' -f ($svc.PrivateMemorySize64 / 1GB)) 'bad')
    }

    # --- моделі: етапи завантаження з журналу або стан із сервісу
    Head 'моделі' $(if ($st.model_memory) { 'пам''ять ваг: відеокарта / оперативна' } else { '' })
    $stages = @(
        @('техніки · пости', 'techniques', 'Завантаження Gemma', ''),
        @('техніки · статті', 'techniques_articles', 'Другий LoRA-адаптер', ''),
        @('підсвітка фрагментів', 'spans', 'Завантаження моделі підсвітки', 'spans'),
        @('політичний шар', 'targets', 'Завантаження політичного шару', 'political'),
        @('теми й конвеєр', '', 'Моделі готові', ''))
    $reached = -1
    if ($loading) { for ($i = 0; $i -lt $stages.Count; $i++) { if ($logLines -match [regex]::Escape($stages[$i][2])) { $reached = $i } } }
    for ($i = 0; $i -lt $stages.Count; $i++) {
        $name, $key, $marker, $sw = $stages[$i]
        $ver = if ($st -and $key) { ([string]$st.models.$key) -replace '_fold0$|_ens$', '' } else { '' }
        if ($st -and $sw -and $st.control.$sw -eq $false) { $mark = '○'; $c = 'warn'; $note = 'вимкнено на пульті' }
        elseif ($st) { $mark = '●'; $c = 'ok'; $note = if ($key) { $ver } else { 'готово' } }
        elseif ($slow) { $mark = '●'; $c = 'ok'; $note = 'завантажено' }
        elseif ($loading -and $i -lt $reached) { $mark = '●'; $c = 'ok'; $note = 'завантажено' }
        elseif ($loading -and $i -eq $reached) { $mark = '►'; $c = 'warn'; $note = 'вантажиться…' }
        else { $mark = '○'; $c = 'dim'; $note = if ($loading) { 'чекає' } else { 'не завантажено' } }
        $mem = if ($st -and $key) { Mem-Of $st.model_memory.$key } else { '' }
        Line (Seg "  $mark " $c) (Seg ('{0,-22}' -f $name) $(if ($c -eq 'dim') { 'dim' } else { 'text' })) (Seg ('{0,-28}' -f $note) $(if ($c -eq 'ok') { 'dim' } else { $c })) (Seg $mem 'text')
    }
    if ($st.model_memory) {
        foreach ($x in @(@('topics', 'теми (e5)'), @('translator', 'переклад (NLLB)'))) {
            $mm = $st.model_memory.($x[0])
            if ($mm) { Line (Seg '  ● ' 'ok') (Seg ('{0,-22}' -f $x[1])) (Seg ('{0,-28}' -f '') 'dim') (Seg (Mem-Of $mm)) }
        }
        $g = 0; $r = 0
        foreach ($p in $st.model_memory.PSObject.Properties) { $g += $p.Value.gpu; $r += $p.Value.ram }
        Line (Seg ('    {0,-50}' -f 'разом ваги') 'dim') (Seg ('{0:N1} відео + {1:N1} ОЗП ГБ' -f ($g / 1024), ($r / 1024)) 'head')
    }
    if ($st -and $null -ne $st.spill_mb) {
        if ([int]$st.spill_mb -gt 600) { Line (Seg "  ⚠ перелив відеопам'яті в ОЗП $(Num $st.spill_mb) МБ — обробка сповільнюється" 'bad') }
        else { Line (Seg "  перелив відеопам'яті в ОЗП: $(Num $st.spill_mb) МБ (норма)" 'dim') }
    }

    # --- Telegram
    Head 'Telegram' $(if ($st) { '' } else { 'дані з бази' })
    if ($st) {
        $state = if ($st.control.live_paused) { 'пауза' } elseif ($st.live.analyzing) { "розбирає $($st.live.analyzing)" } else { 'чекає нових' }
        Pair 'стан' $state 'останній збір' (Time-Of $st.live.last_collect) $(if ($st.control.live_paused) { 'warn' } else { 'ok' }) $(if ($st.live.collect_ok -eq $false) { 'bad' } else { 'text' })
        Pair 'у черзі' (Num $st.live.queue_total) 'нових за запуск' (Num $st.live.total_new)
    }
    Pair 'за 24 години' (Num $db.posts_24h) 'останній пост' (Time-Of $db.last_post)
    Pair 'усього постів' (Num $db.posts)

    # --- сайти й фактчекери
    Head 'сайти й фактчекери' $(if ($st) { '' } else { 'дані з бази' })
    if ($st) {
        $state = if ($st.control.web_paused) { 'пауза' } elseif ($st.web.scoring) { "оцінює $($st.web.scoring)" } elseif ($st.web.running) { 'збирає (RSS)' } else { 'чекає' }
        Pair 'стан' $state 'переклад' "$($st.translate.stream.mode), $(Num $st.translate.stream.titles)" $(if ($st.control.web_paused) { 'warn' } else { 'ok' })
        Pair 'останній цикл' (Time-Of $st.web.last_run) 'наступний' (Time-Of $st.web.next_run)
    }
    Pair 'за 24 години' (Num $db.articles_24h) 'остання стаття' (Time-Of $db.last_article)
    Pair 'усього статей' (Num $db.articles) 'спростувань' "$(Num $db.refutations) · збігів $(Num $db.claim_matches)"
    if ($db) { Pair 'база' "$($db.file) · $(Num $db.size_mb) МБ" }

    # --- помилки поточного запуску
    $errs = @()
    if ($st.live.error) { $errs += "Telegram: $($st.live.error)" }
    foreach ($e in @($st.web.errors)) { if ($e) { $errs += "сайти: $e" } }
    if ($loading -or $st) {
        $errs += @(Get-Content 'C:\Prizma\logs\models.err.log', 'C:\Prizma\logs\web.err.log' -Tail 80 -Encoding UTF8 -ErrorAction SilentlyContinue |
            Where-Object { $_ -match '^(Traceback|[A-Za-z]*(Error|Exception):|ERROR)|^\s*fail:|CUDA out of memory' })
    }
    if ($errs.Count) {
        Head 'помилки'
        $errs | Select-Object -Last 4 | ForEach-Object { Line (Seg "  $(Short $_)" 'bad') }
    }

    # --- журнал
    $tail = if ($st) { @($st.log) } else { $logLines }
    $tail = @(Format-Log $tail | Select-Object -Last 10)
    if ($tail.Count) {
        Head 'журнал' $(if ($st -or $loading -or $slow) { '' } else { 'минулий запуск, {0:dd.MM HH:mm}' -f $log.LastWriteTime })
        $tail | ForEach-Object { Line (Seg "  $(Short $_)" 'dim') }
    }
}
