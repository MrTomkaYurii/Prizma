# Консоль пульта: моделі, конвеєр Telegram, сайти, база, переклад, помилки (дані — /admin/state сервісу моделей).
# Get-PrizmaReport повертає рядки; кожен рядок — @{ s = @( @(текст, колір), … ) }. Лише читає.

function Seg([string]$t, [string]$c = 'text') { , @($t, $c) }
function Line { @{ s = @($args) } }
function Head([string]$t) { Line; Line (Seg $t.ToUpper() 'head') }
function Row([string]$label, [string]$value, [string]$c = 'text') { Line (Seg ('  {0,-22}' -f $label) 'dim') (Seg $value $c) }
function Dot([string]$label, [string]$value, [string]$c) { Line (Seg '  ● ' $c) (Seg ('{0,-24}' -f $label) 'text') (Seg $value 'dim') }
function Short([string]$t, [int]$n = 70) { if ($t.Length -gt $n) { $t.Substring(0, $n - 1) + '…' } else { $t } }
function Num($v) { '{0:N0}' -f [long]$v }
function Time-Of($iso) {
    if (-not $iso) { return '—' }
    try {
        $d = [DateTimeOffset]::Parse([string]$iso, [Globalization.CultureInfo]::InvariantCulture, 'AssumeUniversal').ToLocalTime()
        if ($d.Date -eq (Get-Date).Date) { $d.ToString('HH:mm') } else { $d.ToString('dd.MM HH:mm') }
    } catch { [string]$iso }
}
function Bar([double]$pct, [int]$w = 24) {
    $n = [int][Math]::Round([Math]::Max(0, [Math]::Min(100, $pct)) / 100 * $w)
    , @(('━' * $n), ('━' * ($w - $n)))
}

function Get-GpuLines($spill) {
    $smi = $null
    try { $smi = & nvidia-smi '--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu' '--format=csv,noheader,nounits' 2>$null } catch {}
    if (-not $smi) { Row 'відеокарта' 'nvidia-smi недоступна' 'warn'; return }
    $u, $mu, $mt, $temp = ("$smi" -split ',') | ForEach-Object { $_.Trim() }
    $pct = 100 * [double]$mu / [double]$mt
    $lvl = if ($pct -ge 95) { 'bad' } elseif ($pct -ge 85) { 'warn' } else { 'head' }
    $b = Bar $pct
    Line (Seg ('  {0,-22}' -f 'відеопам''ять') 'dim') (Seg $b[0] $lvl) (Seg $b[1] 'off') (Seg (' {0:N1} з {1:N1} ГБ' -f ([double]$mu / 1024), ([double]$mt / 1024)))
    Row 'відеокарта' "завантаження $u % · $temp °C"
    if ($null -ne $spill) {
        if ([int]$spill -gt 600) { Row 'перелив в ОЗП' "$(Num $spill) МБ — обробка сповільнюється" 'bad' } else { Row 'перелив в ОЗП' "$(Num $spill) МБ · норма" 'ok' }
    }
}

function Get-PrizmaReport([string]$StateFile = '') {
    $st = $null
    $listening = [bool](Get-NetTCPConnection -LocalPort 8077 -State Listen -ErrorAction SilentlyContinue)
    try {
        if ($StateFile) { $st = Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json }
        elseif ($listening) {
            $r = Invoke-WebRequest 'http://127.0.0.1:8077/admin/state' -UseBasicParsing -TimeoutSec 4
            $st = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
        }
    } catch {}

    Line (Seg 'СТАН СИСТЕМИ' 'title') (Seg ('   оновлено {0:HH:mm:ss}' -f (Get-Date)) 'dim')

    if (-not $st) {
        Head 'моделі'
        if ($listening) { Row 'сервіс' 'запускається: моделі вантажаться близько хвилини' 'warn' }
        else { Row 'сервіс' 'зупинений — натисніть «Запустити»' 'dim' }
        Get-GpuLines $null
        $db = Get-ChildItem 'C:\Prizma\data\app\app_v*.sqlite' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
        if ($db) {
            Head 'база'
            Row 'файл' ('{0} · {1:N0} МБ' -f $db.Name, ($db.Length / 1MB))
            Row 'останні зміни' ('{0:dd.MM.yyyy HH:mm}' -f $db.LastWriteTime)
        }
        return
    }

    # --- моделі
    Head 'моделі'
    $names = @{ techniques = 'техніки · пости'; techniques_articles = 'техніки · статті'; spans = 'підсвітка фрагментів'; targets = 'політичний шар' }
    $switch = @{ spans = 'spans'; targets = 'political' }
    foreach ($k in 'techniques', 'techniques_articles', 'spans', 'targets') {
        $v = $st.models.$k
        if (-not $v) { continue }
        $on = -not ($switch[$k] -and $st.control.($switch[$k]) -eq $false)
        $ver = (([string]$v) -replace '_fold0$|_ens$', '')
        if ($on) { Dot $names[$k] $ver 'ok' } else { Dot $names[$k] 'вимкнено на пульті' 'warn' }
    }
    Get-GpuLines $st.spill_mb

    # --- Telegram
    Head 'Telegram'
    if ($st.control.live_paused) { Row 'стан' 'пауза' 'warn' }
    elseif ($st.live.analyzing) { Row 'стан' "розбирає пости: $($st.live.analyzing)" 'head' }
    else { Row 'стан' 'чекає нових постів' 'ok' }
    Row 'у черзі' (Num $st.live.queue_total)
    Row 'нових за запуск' (Num $st.live.total_new)
    if ($st.live.collect_ok -eq $false) { Row 'останній збір' "$(Time-Of $st.live.last_collect) · не вдався" 'bad' } else { Row 'останній збір' (Time-Of $st.live.last_collect) }

    # --- сайти
    Head 'сайти й фактчекери'
    if ($st.control.web_paused) { Row 'стан' 'пауза' 'warn' }
    elseif ($st.web.scoring) { Row 'стан' "оцінює статті: $($st.web.scoring)" 'head' }
    elseif ($st.web.running) { Row 'стан' 'збирає (RSS)' 'head' }
    else { Row 'стан' 'чекає' 'ok' }
    Row 'останній цикл' (Time-Of $st.web.last_run)
    Row 'наступний' (Time-Of $st.web.next_run)

    # --- база й переклад
    Head 'база'
    Row 'файл' "$($st.db.file) · $($st.db.size_mb) МБ"
    Row 'постів / статей' "$(Num $st.db.posts) / $(Num $st.db.articles)"
    Row 'спростувань / збігів' "$(Num $st.db.refutations) / $(Num $st.db.claim_matches)"
    Row 'останній пост' (Time-Of $st.db.last_post)
    $mode = @{ off = 'вимкнено'; titles = 'лише заголовки'; full = 'заголовки й тексти' }[[string]$st.translate.stream.mode]
    Row 'переклад' "$mode · перекладено $(Num $st.translate.stream.titles)"

    # --- помилки (лише поточного запуску)
    $errs = @()
    if ($st.live.error) { $errs += "Telegram: $($st.live.error)" }
    foreach ($e in @($st.web.errors)) { if ($e) { $errs += "сайти: $e" } }
    if ($errs.Count) {
        Head 'помилки'
        $errs | Select-Object -Last 4 | ForEach-Object { Line (Seg "  $(Short $_ 74)" 'bad') }
    }
    Head 'останні події'
    @($st.log) | Where-Object { $_ } | Select-Object -Last 5 | ForEach-Object { Line (Seg "  $(Short $_ 74)" 'dim') }
}
