# Пульт «ПРИЗМИ» (ярлик «ПРИЗМА — пульт» на робочому столі): стан сервісу моделей, сайту, тунелю й доступу
# з інтернету; кнопки «Запустити», «Зупинити», «Перезапустити», «Відкрити сайт», «Журнали». Оновлюється кожні 3 с.
# Ліворуч унизу — шкали ресурсів; праворуч — консоль: моделі, Telegram, сайти й фактчекери, помилки, журнал (panel_info.ps1).
Add-Type -AssemblyName System.Windows.Forms, System.Drawing, System.Net.Http
[System.Windows.Forms.Application]::EnableVisualStyles()

$URL   = 'https://prizma-news.pp.ua/'
$LOGS  = 'C:\prizma\logs'
$BG    = [System.Drawing.Color]::FromArgb(10, 10, 10)
$CARD  = [System.Drawing.Color]::FromArgb(24, 24, 24)
$TEXT  = [System.Drawing.Color]::FromArgb(235, 235, 235)
$DIM   = [System.Drawing.Color]::FromArgb(140, 140, 140)
$YEL   = [System.Drawing.Color]::FromArgb(255, 212, 0)
$GREEN = [System.Drawing.Color]::FromArgb(46, 204, 113)
$RED   = [System.Drawing.Color]::FromArgb(255, 90, 54)
$AMBER = [System.Drawing.Color]::FromArgb(240, 170, 40)
$F     = New-Object System.Drawing.Font('Segoe UI', 10)
$FB    = New-Object System.Drawing.Font('Segoe UI Semibold', 11)
$FT    = New-Object System.Drawing.Font('Segoe UI', 16, [System.Drawing.FontStyle]::Bold)

$form = New-Object System.Windows.Forms.Form
$form.Text = 'ПРИЗМА — пульт'; $form.BackColor = $BG; $form.ForeColor = $TEXT
$form.ClientSize = New-Object System.Drawing.Size(1280, 700); $form.StartPosition = 'CenterScreen'
$form.MinimumSize = New-Object System.Drawing.Size(1000, 720)
if (Test-Path "$PSScriptRoot\prizma.ico") { $form.Icon = New-Object System.Drawing.Icon("$PSScriptRoot\prizma.ico") }

$title = New-Object System.Windows.Forms.Label
$title.Text = 'ПРИЗМА'; $title.Font = $FT; $title.ForeColor = $YEL; $title.AutoSize = $true
$title.Location = New-Object System.Drawing.Point(20, 14); $form.Controls.Add($title)
$sub = New-Object System.Windows.Forms.Label
$sub.Text = $URL; $sub.Font = $F; $sub.ForeColor = $DIM; $sub.AutoSize = $true
$sub.Location = New-Object System.Drawing.Point(140, 22); $form.Controls.Add($sub)

# Рядки стану: крапка, назва, деталі (PID, пам'ять, час роботи)
$rows = @{}
$items = @(
    @{ key = 'models'; name = 'Сервіс моделей (:8077)'; hint = 'збір Telegram і сайтів, моделі, запис у базу' },
    @{ key = 'web';    name = 'Сайт (:5095)';           hint = 'вебзастосунок у публічному режимі' },
    @{ key = 'tunnel'; name = 'Тунель Cloudflare';      hint = 'тунель до prizma-news.pp.ua' },
    @{ key = 'public'; name = 'Доступ з інтернету';     hint = 'перевірка відповіді сайту ззовні' }
)
$y = 64
foreach ($it in $items) {
    $p = New-Object System.Windows.Forms.Panel
    $p.BackColor = $CARD; $p.Location = New-Object System.Drawing.Point(20, $y); $p.Size = New-Object System.Drawing.Size(580, 58)
    $dot = New-Object System.Windows.Forms.Label
    $dot.Text = '●'; $dot.Font = New-Object System.Drawing.Font('Segoe UI', 16); $dot.ForeColor = $DIM
    $dot.AutoSize = $true; $dot.Location = New-Object System.Drawing.Point(10, 12)
    $nm = New-Object System.Windows.Forms.Label
    $nm.Text = $it.name; $nm.Font = $FB; $nm.ForeColor = $TEXT; $nm.AutoSize = $true
    $nm.Location = New-Object System.Drawing.Point(44, 8)
    $dt = New-Object System.Windows.Forms.Label
    $dt.Text = $it.hint; $dt.Font = $F; $dt.ForeColor = $DIM; $dt.AutoSize = $true
    $dt.Location = New-Object System.Drawing.Point(44, 31)
    $st = New-Object System.Windows.Forms.Label
    $st.Text = '…'; $st.Font = $FB; $st.ForeColor = $DIM; $st.AutoSize = $false; $st.TextAlign = 'MiddleRight'
    $st.Size = New-Object System.Drawing.Size(170, 24); $st.Location = New-Object System.Drawing.Point(400, 16)
    $p.Controls.AddRange(@($dot, $nm, $dt, $st)); $form.Controls.Add($p)
    $rows[$it.key] = @{ dot = $dot; det = $dt; st = $st; hint = $it.hint }
    $y += 68
}

$msg = New-Object System.Windows.Forms.Label
$msg.Font = $F; $msg.ForeColor = $DIM; $msg.AutoSize = $false
$msg.Size = New-Object System.Drawing.Size(255, 22); $msg.Location = New-Object System.Drawing.Point(345, 20); $msg.TextAlign = 'MiddleRight'; $msg.AutoEllipsis = $true
$form.Controls.Add($msg)

function New-Btn([string]$label, [int]$x, [int]$y, [int]$w, [bool]$accent) {
    $b = New-Object System.Windows.Forms.Button
    $b.Text = $label; $b.Font = $FB; $b.FlatStyle = 'Flat'; $b.Cursor = 'Hand'
    $b.Location = New-Object System.Drawing.Point($x, $y); $b.Size = New-Object System.Drawing.Size($w, 42)
    if ($accent) { $b.BackColor = $YEL; $b.ForeColor = [System.Drawing.Color]::Black; $b.FlatAppearance.BorderSize = 0 }
    else { $b.BackColor = $CARD; $b.ForeColor = $TEXT; $b.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(60, 60, 60) }
    $form.Controls.Add($b); return $b
}
$bStart   = New-Btn 'Запустити'     20 336 187 $true
$bStop    = New-Btn 'Зупинити'      217 336 186 $false
$bRestart = New-Btn 'Перезапустити' 413 336 187 $false
$bOpen    = New-Btn 'Відкрити сайт' 20 388 383 $false
$bLogs    = New-Btn 'Журнали'       413 388 187 $false

# Шкали ресурсів під кнопками
$res = New-Object System.Windows.Forms.Panel
$res.BackColor = $CARD; $res.Location = New-Object System.Drawing.Point(20, 440); $res.Size = New-Object System.Drawing.Size(580, 240)
$res.Anchor = 'Top, Bottom, Left'
$form.Controls.Add($res)
$meters = @{}
$my = 18
foreach ($it in @(@('vram', 'Відеопам''ять'), @('gpu', 'Відеокарта'), @('ram', 'Оперативна пам''ять'), @('cpu', 'Процесор'))) {
    $nm = New-Object System.Windows.Forms.Label
    $nm.Text = $it[1]; $nm.Font = $F; $nm.ForeColor = $TEXT; $nm.AutoSize = $true; $nm.Location = New-Object System.Drawing.Point(14, $my)
    $val = New-Object System.Windows.Forms.Label
    $val.Text = '…'; $val.Font = $F; $val.ForeColor = $DIM; $val.TextAlign = 'MiddleRight'
    $val.Size = New-Object System.Drawing.Size(220, 20); $val.Location = New-Object System.Drawing.Point(346, $my)
    $back = New-Object System.Windows.Forms.Panel
    $back.BackColor = [System.Drawing.Color]::FromArgb(48, 48, 48)
    $back.Location = New-Object System.Drawing.Point(16, ($my + 26)); $back.Size = New-Object System.Drawing.Size(548, 8)
    $fill = New-Object System.Windows.Forms.Panel
    $fill.BackColor = $YEL; $fill.Size = New-Object System.Drawing.Size(0, 8)
    $back.Controls.Add($fill); $res.Controls.AddRange(@($nm, $val, $back))
    $meters[$it[0]] = @{ val = $val; fill = $fill; back = $back }
    $my += 56
}

# Консоль праворуч: дані збирає окремий потік (panel_info.ps1), щоб вікно не підвисало
$conBg = [System.Drawing.Color]::FromArgb(17, 17, 17)
$conBox = New-Object System.Windows.Forms.Panel
$conBox.BackColor = $conBg; $conBox.Padding = New-Object System.Windows.Forms.Padding(18, 14, 8, 10)
$conBox.Location = New-Object System.Drawing.Point(620, 64); $conBox.Size = New-Object System.Drawing.Size(640, 616)
$conBox.Anchor = 'Top, Bottom, Left, Right'
$con = New-Object System.Windows.Forms.RichTextBox
$con.ReadOnly = $true; $con.WordWrap = $false; $con.BorderStyle = 'None'; $con.DetectUrls = $false
$con.BackColor = $conBg; $con.ForeColor = $TEXT; $con.Dock = 'Fill'; $con.ScrollBars = 'Vertical'
$mono = if ((New-Object System.Drawing.Text.InstalledFontCollection).Families.Name -contains 'Cascadia Mono') { 'Cascadia Mono' } else { 'Consolas' }
$con.Font = New-Object System.Drawing.Font($mono, 9.5)
$conTitle = New-Object System.Drawing.Font($mono, 11, [System.Drawing.FontStyle]::Bold)
$conHead = New-Object System.Drawing.Font($mono, 9.5, [System.Drawing.FontStyle]::Bold)
$con.Text = 'збираю відомості…'
$conBox.Controls.Add($con); $form.Controls.Add($conBox)
$COLORS = @{ text = $TEXT; dim = $DIM; head = $YEL; title = $TEXT; ok = $GREEN; warn = $AMBER; bad = $RED
             off = [System.Drawing.Color]::FromArgb(55, 55, 55) }

# Смужка-«призма» під заголовком і темний заголовок вікна
$spectrum = 'FF3B30', 'FF6A2B', 'FF9F1C', 'FFD400', 'C6E33A', '3DDC84', '2EC4B6', '3A9BFF', '6B73FF', 'A76BFF'
for ($i = 0; $i -lt $spectrum.Count; $i++) {
    $seg = New-Object System.Windows.Forms.Panel
    $seg.BackColor = [System.Drawing.ColorTranslator]::FromHtml('#' + $spectrum[$i])
    $seg.Location = New-Object System.Drawing.Point((20 + 58 * $i), 52); $seg.Size = New-Object System.Drawing.Size(58, 3)
    $form.Controls.Add($seg)
}

Add-Type -Namespace Prizma -Name Win -ReferencedAssemblies System.Drawing -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")]
public static extern System.IntPtr SendMessage(System.IntPtr h, int msg, System.IntPtr w, ref System.Drawing.Point p);
[System.Runtime.InteropServices.DllImport("dwmapi.dll")]
public static extern int DwmSetWindowAttribute(System.IntPtr h, int attr, ref int value, int size);
'@
$dark = 1; [void][Prizma.Win]::DwmSetWindowAttribute($form.Handle, 20, [ref]$dark, 4)

$sync = [hashtable]::Synchronized(@{ stop = $false; lines = $null; res = $null; loading = $false; stamp = 0 })
$rs = [runspacefactory]::CreateRunspace(); $rs.Open()
$worker = [powershell]::Create(); $worker.Runspace = $rs
[void]$worker.AddScript({
    param($sync, $script)
    . $script
    $dir = Split-Path $script -Parent
    while (-not $sync.stop) {
        try { $sync.res = Get-PrizmaResources; $sync.lines = @(Get-PrizmaReport -Dir $dir); $sync.loading = $script:loading } catch { $sync.lines = @(@{ s = @( , @("не вдалося зібрати відомості: $_", 'bad')) }) }
        $sync.stamp++
        for ($i = 0; $i -lt 30 -and -not $sync.stop; $i++) { Start-Sleep -Milliseconds 100 }
    }
}).AddArgument($sync).AddArgument("$PSScriptRoot\panel_info.ps1")

$script:shown = 0
function Update-Console {
    if ($sync.stamp -eq $script:shown -or $con.SelectionLength -gt 0) { return }   # виділений текст не чіпаємо (щоб скопіювати)
    $script:shown = $sync.stamp
    foreach ($k in $meters.Keys) {
        $v = $sync.res.$k
        if (-not $v) { continue }
        $m = $meters[$k]; $m.val.Text = $v.text
        $m.fill.Width = [int]($m.back.Width * [Math]::Max(0, [Math]::Min(100, $v.pct)) / 100)
        $m.fill.BackColor = if ($v.pct -ge 95) { $RED } elseif ($v.pct -ge 85) { $AMBER } else { $YEL }
    }
    $pos = New-Object System.Drawing.Point
    [void][Prizma.Win]::SendMessage($con.Handle, 0x4DD, [IntPtr]::Zero, [ref]$pos)   # запам'ятати прокрутку
    $con.SuspendLayout(); $con.Clear()
    foreach ($l in $sync.lines) {
        foreach ($g in $l.s) {
            $con.SelectionFont = if ($g[1] -eq 'title') { $conTitle } elseif ($g[1] -eq 'head') { $conHead } else { $con.Font }
            $con.SelectionColor = $COLORS[$g[1]]; $con.AppendText($g[0])
        }
        $con.AppendText("`n")
    }
    $con.Select(0, 0)
    [void][Prizma.Win]::SendMessage($con.Handle, 0x4DE, [IntPtr]::Zero, [ref]$pos)
    $con.ResumeLayout()
}

function Get-PortProc([int]$port) {
    $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue }
}
function Format-Proc($p) {
    if (-not $p) { return '' }
    $up = ''
    try { $s = (Get-Date) - $p.StartTime; $up = if ($s.TotalHours -ge 1) { '{0:%h} год {0:%m} хв' -f $s } else { '{0:%m} хв' -f $s } } catch {}
    'PID {0} · {1:N0} МБ · працює {2}' -f $p.Id, ($p.WorkingSet64 / 1MB), $up
}
function Set-Row([string]$key, [string]$state, [string]$detail) {
    $r = $rows[$key]
    switch ($state) {
        'ok'   { $r.dot.ForeColor = $GREEN; $r.st.ForeColor = $GREEN; $r.st.Text = 'працює' }
        'off'  { $r.dot.ForeColor = $RED;   $r.st.ForeColor = $RED;   $r.st.Text = 'зупинено' }
        'wait' { $r.dot.ForeColor = $AMBER; $r.st.ForeColor = $AMBER; $r.st.Text = 'перевіряю…' }
        'load' { $r.dot.ForeColor = $AMBER; $r.st.ForeColor = $AMBER; $r.st.Text = 'завантажується' }
    }
    $r.det.Text = if ($detail) { $detail } else { $r.hint }
}

# Перевірка доступу ззовні — асинхронно, щоб вікно не підвисало
$http = New-Object System.Net.Http.HttpClient; $http.Timeout = [TimeSpan]::FromSeconds(10)
$script:pubTask = $null; $script:pubOk = $null; $script:pubAt = [DateTime]::MinValue

function Update-Status {
    $m = Get-PortProc 8077; $w = Get-PortProc 5095
    $t = Get-Process cloudflared -ErrorAction SilentlyContinue | Select-Object -First 1
    Set-Row 'models' $(if ($sync.loading) { 'load' } elseif ($m) { 'ok' } else { 'off' }) (Format-Proc $m)
    Set-Row 'web'    $(if ($w) { 'ok' } else { 'off' }) (Format-Proc $w)
    Set-Row 'tunnel' $(if ($t) { 'ok' } else { 'off' }) (Format-Proc $t)

    if ($script:pubTask -and $script:pubTask.IsCompleted) {
        $script:pubOk = (-not $script:pubTask.IsFaulted) -and (-not $script:pubTask.IsCanceled) -and $script:pubTask.Result.IsSuccessStatusCode
        $script:pubTask = $null; $script:pubAt = Get-Date
    }
    if (-not $script:pubTask -and ((Get-Date) - $script:pubAt).TotalSeconds -ge 10) {
        $script:pubTask = $http.GetAsync($URL)
    }
    if ($null -eq $script:pubOk) { Set-Row 'public' 'wait' '' }
    elseif ($script:pubOk) { Set-Row 'public' 'ok' ('відповідає · перевірено о {0:HH:mm:ss}' -f $script:pubAt) }
    else { Set-Row 'public' 'off' ('не відповідає · перевірено о {0:HH:mm:ss}' -f $script:pubAt) }

    $all = $m -and $w -and $t
    if ($script:op -and $script:op.HasExited) { $script:op = $null; $msg.Text = $script:opDone; Reset-Public }
    $bStart.Enabled = -not $all -and -not $script:op -and -not $sync.loading; $bStop.Enabled = [bool]($m -or $w -or $t) -and -not $script:op
    $bRestart.Enabled = -not $script:op
}
function Reset-Public { $script:pubOk = $null; $script:pubAt = [DateTime]::MinValue }

# Скрипти запуску й зупинки виконуються без очікування: Start-Process -Wait чекає і на всі дочірні процеси, тобто на
# самі сервіси, і вікно зависало. Про завершення скрипту пульт дізнається за таймером (Update-Status).
$script:op = $null; $script:opDone = ''
function Start-Op([string[]]$files, [string]$busy, [string]$done) {
    $cmd = ($files | ForEach-Object { "& '$PSScriptRoot\$_'" }) -join '; Start-Sleep -Seconds 2; '
    $msg.Text = $busy; $script:opDone = $done
    $script:op = Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', "`"$cmd`"" -WindowStyle Hidden -PassThru
    Reset-Public; Update-Status
}
$bStart.Add_Click({
    Start-Op 'start_prizma_public.ps1' 'Запускаю… сервіс моделей вантажить моделі близько хвилини.' 'Запущено; моделі довантажуються — стан у консолі праворуч.'
})
$bStop.Add_Click({
    $r = [System.Windows.Forms.MessageBox]::Show('Зупинити ПРИЗМУ? Сайт стане недоступним з інтернету.', 'ПРИЗМА', 'YesNo', 'Question')
    if ($r -ne 'Yes') { return }
    Start-Op 'stop_prizma_public.ps1' 'Зупиняю…' 'Зупинено.'
})
$bRestart.Add_Click({
    Start-Op 'stop_prizma_public.ps1', 'start_prizma_public.ps1' 'Перезапускаю…' 'Перезапущено; сервіс моделей підніметься приблизно за хвилину.'
})
$bOpen.Add_Click({ Start-Process $URL })
$bLogs.Add_Click({ New-Item -ItemType Directory -Force $LOGS | Out-Null; Start-Process explorer.exe $LOGS })

$timer = New-Object System.Windows.Forms.Timer; $timer.Interval = 3000
$timer.Add_Tick({ Update-Status })
$conTimer = New-Object System.Windows.Forms.Timer; $conTimer.Interval = 500
$conTimer.Add_Tick({ Update-Console })
$form.Add_Shown({ Update-Status; $timer.Start(); $script:job = $worker.BeginInvoke(); $conTimer.Start() })
$form.Add_FormClosed({ $timer.Stop(); $conTimer.Stop(); $sync.stop = $true; $http.Dispose() })
[void]$form.ShowDialog()
$worker.Stop(); $worker.Dispose(); $rs.Close()
