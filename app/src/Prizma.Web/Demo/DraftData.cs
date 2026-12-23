using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;
using Prizma.Domain.Sources;
using Prizma.Infrastructure.AppDb;

namespace Prizma.Web.Demo;

/// <summary>Новина в чернетці: пост з джерела, віднесений до теми, з результатом (демо-)аналізу.</summary>
public sealed record DraftNews(
    string Id, string SourceHandle, string TopicId, DateTime Date, string Title, string Text, int Views,
    PostAnalysis Analysis, DraftPhoto? Photo)
{
    /// <summary>Політичний пост (relevant_p ≥ 0,7): для нього показуємо політичний шар — мішені, тон, наративи.</summary>
    public bool Political { get; init; }
    /// <summary>Адреса фото поста (/media/канал/номер.jpg), якщо файл зібрано.</summary>
    public string? PhotoUrl { get; init; }
    /// <summary>Коли пост оцінив живий конвеєр (null — пакетний експорт).</summary>
    public DateTime? IngestedAt { get; init; }
    /// <summary>Стаття онлайн-видання (крок 10), а не пост Telegram.</summary>
    public bool IsArticle { get; init; }
    /// <summary>Адреса оригіналу статті.</summary>
    public string? Url { get; init; }
}

/// <summary>Спростування фактчекера: що саме спростовано, вердикт і де прочитати.</summary>
public sealed record DraftRefutation(string Id, string Factchecker, DateTime Date, string Title, string Claim, string? Verdict, string Url)
{
    public string FactcheckerName => Factchecker switch
    {
        "web:stopfake.org" => "StopFake",
        "web:voxukraine.org" => "VoxCheck",
        "web:behindthenews.ua" => "Behind the News",
        "web:cpd.gov.ua" => "Центр протидії дезінформації",
        _ => Factchecker.Replace("web:", ""),
    };
    /// <summary>Вердикт для показу; без вердикту — «матеріал фактчекера».</summary>
    public string VerdictText => string.IsNullOrEmpty(Verdict) ? "матеріал фактчекера" : char.ToUpper(Verdict[0]) + Verdict[1..];
    public bool IsFalse => Verdict is "фейк" or "фотофейк" or "відеофейк" or "маніпуляція" or "манипуляция" or "неправда" or "fake" or "manipulation";
}

/// <summary>Збіг поста/статті зі спростуванням (прототип: ембедінги e5 + частка спільних слів).</summary>
public sealed record DraftClaimMatch(DraftRefutation Refutation, string NewsId, double Score, double Overlap, bool After, string Stance = "")
{
    /// <summary>Пост сам спростовує / заперечує твердження (не «поширює» його).</summary>
    public bool Debunks => Stance == "debunk";
}

/// <summary>Показники джерела з політичного шару й SQI (лише для реальних даних).</summary>
public sealed record SourceStats(double? SqiRaw, double? ShareRu, double? SharePolitical, double? K3);

/// <summary>Фото з ознаками маніпуляції: що з ним не так і де воно вже з'являлося.</summary>
public sealed record DraftPhoto(string Issue, DateOnly FirstSeen, string FirstSeenWhere);

public sealed record DraftTopic(string Id, string Title, string[] Keywords);

public sealed record DraftSource(Source Source, SqiScore Sqi, string Description)
{
    /// <summary>Чи обчислено SQI (false — лише якщо в базі немає індексу джерела).</summary>
    public bool Rated { get; init; } = true;
    /// <summary>Для сайтів — місце серед сайтів: high / mid / low (третини за SQI-E) або few (замало свіжих статей).
    /// SQI сайтів рахується за абзацами статей іншою моделлю, тож шкала не збігається з каналами — словесна оцінка відносна.</summary>
    public string? SiteBand { get; init; }
    /// <summary>Адреса сайту (для онлайн-видань).</summary>
    public string? Url { get; init; }
}

/// <summary>
/// ЧЕРНЕТКОВІ ДАНІ для макетів сторінок: вигадані джерела, теми й новини. Не реальні канали —
/// щоб не приписувати реальним організаціям вигадані оцінки. Замінить читання з БД через Application.
/// </summary>
public sealed class DraftData
{
    public IReadOnlyList<DraftSource> Sources { get; private set; } = [];
    public IReadOnlyList<DraftTopic> Topics { get; private set; } = [];
    public IReadOnlyList<DraftNews> News { get; private set; } = [];
    /// <summary>Статті онлайн-видань — окремо від постів: оцінки моделей на статтях ще перевіряються (крок 10),
    /// тому вони не входять у загальну статистику тем, технік і політики.</summary>
    public IReadOnlyList<DraftNews> Articles { get; private set; } = [];
    /// <summary>Пости й статті разом — для стрічок з перемикачем типу джерел (тип кожного видно за міткою).</summary>
    public IEnumerable<DraftNews> All => News.Concat(Articles);
    public IReadOnlyList<DraftRefutation> Refutations { get; private set; } = [];
    public IReadOnlyList<DraftClaimMatch> ClaimMatches { get; private set; } = [];
    /// <summary>Корпусна довідка графа поширення (крок 09): показники каскадів за весь період збору.</summary>
    public DiffusionCorpus? Diffusion { get; private set; }
    private ILookup<string, DraftClaimMatch> _matchesByNews = Array.Empty<DraftClaimMatch>().ToLookup(m => m.NewsId);
    private ILookup<string, DraftClaimMatch> _matchesByRef = Array.Empty<DraftClaimMatch>().ToLookup(m => m.Refutation.Id);

    /// <summary>Чи завантажено реальні результати моделей (база app_*.sqlite), а не вигадані чернеткові дані.</summary>
    public bool IsReal { get; private set; }
    /// <summary>«Зараз» для інтерфейсу: кінець вікна даних (у демо — фіксована дата).</summary>
    public DateTime Now { get; private set; } = new(2026, 10, 13, 18, 0, 0);
    public string ModelVersion { get; private set; } = DemoAnalyzer.Version;
    public IReadOnlyDictionary<string, string> Meta { get; private set; } = new Dictionary<string, string>();
    public IReadOnlyDictionary<string, SourceStats> Stats { get; private set; } = new Dictionary<string, SourceStats>();
    public SourceStats? StatsOf(string handle) => Stats.GetValueOrDefault(handle);
    public IEnumerable<DraftNews> PoliticalNews => News.Where(n => n.Political);

    private static DraftData? _current;

    /// <summary>Останній прочитаний рядок бази застосунку (далі дочитуються лише нові).</summary>
    public long LastRowId { get; private set; }

    /// <summary>Нові пости від живого конвеєра (викликається з фонового потоку).</summary>
    public event Action<IReadOnlyList<DraftNews>>? NewsArrived;

    private readonly Lock _appendLock = new();

    /// <summary>Оновлює теми, належність постів до тем і фото (живий конвеєр змінює їх кожен цикл).</summary>
    public void ApplyUpdates(IReadOnlyList<DraftTopic> topics, IReadOnlyDictionary<string, RecentUpdate> updates)
    {
        lock (_appendLock)
        {
            Topics = topics;
            var changed = false;
            var list = News.Select(n =>
            {
                if (!updates.TryGetValue(n.Id, out var u)) return n;
                var tid = u.TopicId ?? "";
                var photo = RealData.Photo(u.PhotoFirstDate, u.PhotoFirstChannel, u.PhotoFirstMsg);
                var url = n.PhotoUrl ?? RealData.PhotoUrlOf(n.Id);
                if (tid == n.TopicId && (photo is null) == (n.Photo is null) && url == n.PhotoUrl) return n;
                changed = true;
                return n with { TopicId = tid, Photo = photo, PhotoUrl = url };
            }).ToList();
            if (changed) News = list;
            // статті сайтів: тему призначає живий цикл сайтів (центроїд постів теми), фото не перевіряються
            var artChanged = false;
            var arts = Articles.Select(n =>
            {
                if (!updates.TryGetValue(n.Id, out var u) || (u.TopicId ?? "") == n.TopicId) return n;
                artChanged = true;
                return n with { TopicId = u.TopicId ?? "" };
            }).ToList();
            if (artChanged) Articles = arts;
        }
    }

    /// <summary>Замінює змінені пости (нові фрагменти з технікою, знайдений повтор фото).</summary>
    public void Replace(IReadOnlyList<DraftNews> changed)
    {
        if (changed.Count == 0) return;
        lock (_appendLock)
        {
            var map = changed.ToDictionary(n => n.Id);
            News = News.Select(n => map.TryGetValue(n.Id, out var c) ? c with { TopicId = n.TopicId } : n).ToList();
        }
    }

    /// <summary>Додає нові пости (атомарна заміна списку: сторінки, що вже читають старий список, не ламаються).</summary>
    public void Append(IReadOnlyList<DraftNews> fresh, long lastRowId)
    {
        var articles = fresh.Where(n => n.IsArticle).ToList();  // статті живого циклу сайтів — окремим списком
        fresh = fresh.Where(n => !n.IsArticle).ToList();
        if (articles.Count > 0)
            lock (_appendLock)
            {
                var have = Articles.Select(n => n.Id).ToHashSet();
                var addArt = articles.Where(n => !have.Contains(n.Id)).ToList();
                Articles = addArt.Concat(Articles).OrderByDescending(n => n.Date).ToList();
                if (addArt.Count > 0 && addArt.Max(n => n.Date) > Now) Now = addArt.Max(n => n.Date);
            }
        if (fresh.Count == 0) { LastRowId = Math.Max(LastRowId, lastRowId); return; }
        lock (_appendLock)
        {
            var ids = News.Select(n => n.Id).ToHashSet();
            var add = fresh.Where(n => !ids.Contains(n.Id)).ToList();
            News = add.Concat(News).OrderByDescending(n => n.Date).ToList();
            LastRowId = Math.Max(LastRowId, lastRowId);
            if (add.Count > 0 && add.Max(n => n.Date) > Now) Now = add.Max(n => n.Date);
            if (add.Count > 0) NewsArrived?.Invoke(add);
        }
    } // для статичних методів трендів (сервіс — singleton)

    public DraftData(DemoAnalyzer analyzer, AppDbReader db)
    {
        _current = this;
        if (db.Exists)
        {
            RealData.Load(this, db);
            return;
        }
        Topics =
        [
            new("mobilization", "Мобілізація і ТЦК", ["мобілізація", "ТЦК", "повістки", "відстрочка"]),
            new("energy", "Енергетика й відключення", ["відключення", "графіки", "ТЕС", "зима"]),
            new("talks", "Переговори й міжнародна допомога", ["переговори", "допомога", "партнери", "саміт"]),
            new("prices", "Ціни й економіка", ["ціни", "тарифи", "гривня", "інфляція"]),
            new("front", "Фронт: Харківщина", ["Харківщина", "обстріли", "евакуація", "ЗСУ"]),
            new("courts", "Корупція й суди", ["НАБУ", "суд", "хабар", "застава"]),
            new("veterans", "Ветерани й реабілітація", ["ветерани", "реабілітація", "виплати", "протези"]),
            new("education", "Освіта під час війни", ["школи", "НМТ", "укриття", "онлайн"]),
            new("rebuild", "Відбудова", ["відбудова", "житло", "гранти", "ремонт"]),
            new("health", "Медицина", ["лікарні", "ліки", "реформа", "черги"]),
            new("media", "Медіа й довіра до новин", ["ЗМІ", "телемарафон", "фейки", "блогери"]),
        ];

        Sources =
        [
            new(new("novyny_247", "Новини 24/7", SourceKind.TelegramChannel, SourceGroup.ImiWhite), new(0.86, 0.80, 0.91), "Загальнонаціональні новини, короткі повідомлення."),
            new(new("hromadskyi_ohliad", "Громадський огляд", SourceKind.Website, SourceGroup.ImiWhite), new(0.82, 0.74, 0.88), "Онлайн-видання, аналітика й розслідування."),
            new(new("analityka_ua", "Канал «Аналітика»", SourceKind.TelegramChannel, SourceGroup.Unlabeled), new(0.63, 0.52, 0.72), "Авторський канал з коментарями до новин."),
            new(new("visnyk_skhodu", "Вісник Сходу", SourceKind.TelegramChannel, SourceGroup.Unlabeled), new(0.55, 0.41, 0.67), "Регіональні новини, мало постів — широкий інтервал."),
            new(new("pravda_tut", "«Правда тут»", SourceKind.TelegramChannel, SourceGroup.OfficialList), new(0.31, 0.24, 0.39), "Анонімний канал з переліку СБУ / РНБО."),
            new(new("insider_z", "Інсайдер Z", SourceKind.TelegramChannel, SourceGroup.OfficialList), new(0.27, 0.19, 0.36), "Анонімний канал з переліку СБУ / РНБО."),
        ];

        var now = new DateTime(2026, 10, 13, 18, 0, 0);
        (string src, string topic, double hoursAgo, string text, DraftPhoto? photo)[] raw =
        [
            ("pravda_tut", "mobilization", 2, "ТЦК знову вийшли на полювання. Людолови хапають чоловіків просто біля метро, а влада мовчить. Всі вже розуміють: це не мобілізація, а знищення народу. Ніхто не знає, хто наступний.",
                new("Фото не з цієї події", new DateOnly(2024, 5, 17), "Пост про затримання в іншому місті, 17.05.2024")),
            ("novyny_247", "mobilization", 3, "Міністерство оборони роз'яснило порядок оновлення військово-облікових даних через застосунок. Зміни набувають чинності з 1 листопада, консультації доступні на гарячій лінії.", null),
            ("insider_z", "mobilization", 5, "Насправді мобілізацію посилять уже взимку, але від нас це приховують. Депутати тим часом відпочивають за кордоном. Як завжди, ганьба.", null),
            ("hromadskyi_ohliad", "mobilization", 9, "Розслідування: у трьох областях виявили порушення під час вручення повісток. Прокуратура відкрила провадження, двох посадовців відсторонено.", null),
            ("analityka_ua", "energy", 1, "Графіки відключень знову змінили. Більшість вже давно зрозуміла, що до зими система не готова, і катастрофа неминуча.", null),
            ("novyny_247", "energy", 4, "Укренерго оприлюднило графіки стабілізаційних відключень на завтра. Для Києва — до двох черг у вечірні години.", null),
            ("visnyk_skhodu", "energy", 7, "Після ремонту на підстанції світло повернули в 12 населених пунктах району. Аварійні бригади працюють і далі.", null),
            ("insider_z", "talks", 2, "Захід критикує нас за корупцію? А у вас самих що, все чесно? Партнери давно готують зраду, і катастрофа для України неминуча.",
                new("Колаж видає старі кадри за нові", new DateOnly(2023, 2, 24), "Добірка фото з річниці вторгнення, 24.02.2023")),
            ("hromadskyi_ohliad", "talks", 6, "Під час саміту в Брюсселі партнери погодили новий пакет допомоги. Документ передбачає фінансування енергетики та протиповітряної оборони.", null),
            ("analityka_ua", "talks", 10, "Тобто вони хочуть, щоб ми самі все віддали? Свобода і справедливість — лише гасла, коли йдеться про реальні рішення.", null),
            ("pravda_tut", "prices", 3, "Ціни злітають до небес, а влада звітує про перемоги. Черговий доказ того, що країна котиться в прірву.", null),
            ("novyny_247", "prices", 8, "Нацбанк залишив облікову ставку без змін. Інфляція у вересні сповільнилася до 9,1 %.", null),
            ("visnyk_skhodu", "front", 1, "На Харківщині тривають обстріли прикордонних громад. Оголошено обов'язкову евакуацію родин з дітьми з двох сіл.", null),
            ("insider_z", "front", 4, "Розгром на Харківщині вже не приховати — неймовірні втрати, про які мовчать. Кінець близько, всі вже розуміють.", null),
            ("novyny_247", "front", 5, "Генштаб: за добу відбито 14 атак на Харківському напрямку. Ситуація контрольована.", null),
            ("hromadskyi_ohliad", "courts", 6, "ВАКС обрав запобіжний захід заступнику голови обласної ради: застава 3 млн грн. НАБУ підозрює його в отриманні неправомірної вигоди.", null),
            ("pravda_tut", "courts", 8, "Черговий доказ: усі судді куплені, а НАБУ — маріонетка Заходу. Як завжди, справедливості не буде.", null),
            ("novyny_247", "veterans", 11, "Уряд розширив програму безоплатного протезування для ветеранів. Заявку можна подати через ЦНАП або онлайн.", null),
            ("analityka_ua", "veterans", 12, "Ветеранів знову кинули. Ніхто не знає, куди йдуть гроші на реабілітацію, бо від нас це приховують.", null),
            ("visnyk_skhodu", "education", 9, "У трьох громадах області відкрили школи з облаштованими укриттями. Решта навчається змішано.", null),
            ("insider_z", "education", 13, "Освіту знищують на очах: діти вчаться в підвалах, а влада звітує про реформи. Катастрофа для цілого покоління.", null),
            ("hromadskyi_ohliad", "rebuild", 14, "Аудит програми «єВідновлення»: 82 % заявок розглянуто вчасно, у 6 % виявлено завищення кошторисів.", null),
            ("analityka_ua", "rebuild", 15, "Відбудова — це велична історія незламного народу! Свобода і справедливість повертаються в кожен дім.", null),
            ("novyny_247", "health", 10, "МОЗ оновило перелік ліків програми «Доступні ліки»: додано 28 препаратів для лікування серцево-судинних хвороб.", null),
            ("pravda_tut", "health", 16, "Лікарні закривають, а людей кидають помирати. Всі вже розуміють, що реформа — це знищення медицини.", null),
            ("hromadskyi_ohliad", "media", 7, "Дослідження: довіра до телемарафону знизилася до 36 %, водночас зросла частка читачів онлайн-медіа.", null),
            ("insider_z", "media", 17, "Усі ЗМІ брешуть, а журналісти — маріонетки. Правду знайдете лише в нашому каналі.", null),
        ];

        News = raw.Select((r, i) =>
        {
            var title = r.text.Split('.', '?', '!')[0].Trim();
            return new DraftNews($"n{i + 1}", r.src, r.topic, now.AddHours(-r.hoursAgo), title, r.text,
                1200 + (i * 7919 % 48000), analyzer.Analyze(r.text), r.photo);
        }).OrderByDescending(n => n.Date).ToList();
    }

    internal void SetReal(IReadOnlyList<DraftSource> sources, IReadOnlyList<DraftTopic> topics, IReadOnlyList<DraftNews> news,
                          DateTime now, string modelVersion, IReadOnlyDictionary<string, string> meta,
                          IReadOnlyDictionary<string, SourceStats> stats, long lastRowId)
    {
        LastRowId = lastRowId;
        (Sources, Topics, News, Now, ModelVersion, Meta, IsReal, Stats) = (sources, topics, news, now, modelVersion, meta, true, stats);
    }

    internal void SetWebAndFactcheck(IReadOnlyList<DraftNews> articles, IReadOnlyList<DraftRefutation> refutations,
                                     IReadOnlyList<DraftClaimMatch> matches)
    {
        Articles = articles;
        SetFactcheck(refutations, matches);
    }

    internal void SetFactcheck(IReadOnlyList<DraftRefutation> refutations, IReadOnlyList<DraftClaimMatch> matches)
    {
        // спершу індекси, потім списки: сторінка, що читає під час заміни, бачить узгоджені дані
        (_matchesByNews, _matchesByRef) = (matches.ToLookup(m => m.NewsId), matches.ToLookup(m => m.Refutation.Id));
        (Refutations, ClaimMatches) = (refutations, matches);
    }

    internal void SetDiffusion(DiffusionCorpus? corpus) => Diffusion = corpus;

    public DraftSource Source(string handle) => Sources.First(s => s.Source.Handle == handle);
    public DraftTopic? Topic(string id) => Topics.FirstOrDefault(t => t.Id == id);
    public IEnumerable<DraftNews> NewsOf(DraftTopic t) => News.Where(n => n.TopicId == t.Id);
    public IEnumerable<DraftNews> NewsOf(DraftSource s) =>
        s.Source.Kind == SourceKind.Website ? Articles.Where(n => n.SourceHandle == s.Source.Handle) : News.Where(n => n.SourceHandle == s.Source.Handle);
    /// <summary>Пост або стаття за id.</summary>
    public DraftNews? FindNews(string id) => News.FirstOrDefault(n => n.Id == id) ?? Articles.FirstOrDefault(n => n.Id == id);
    /// <summary>Спростування, схожі на твердження в пості чи статті.</summary>
    public IEnumerable<DraftClaimMatch> MatchesOf(string newsId) => _matchesByNews[newsId].OrderByDescending(m => m.Score);
    /// <summary>Пости й статті, що містять спростоване твердження.</summary>
    public IEnumerable<DraftClaimMatch> MatchesOfRefutation(string refId) => _matchesByRef[refId].OrderByDescending(m => m.Score);
    /// <summary>Скільки різних спростованих тверджень поширило джерело.</summary>
    public int RefutedClaimsSpreadBy(string handle) =>
        ClaimMatches.Where(m => m.Refutation.IsFalse && !m.Debunks && FindNews(m.NewsId)?.SourceHandle == handle).Select(m => m.Refutation.Id).Distinct().Count();

    /// <summary>Частка новин з кожною технікою (для «спектральної смуги» теми чи джерела).</summary>
    public static IReadOnlyDictionary<string, double> TechniqueShare(IEnumerable<DraftNews> news)
    {
        var list = news.ToList();
        return Technique.All.ToDictionary(t => t.Code,
            t => list.Count == 0 ? 0 : list.Count(n => n.Analysis.Detected.Any(d => d.Code == t.Code)) / (double)list.Count);
    }

    public IEnumerable<DraftNews> NewsWithNarrative(string code) => News.Where(n => n.Analysis.Narratives.Any(x => x.Code == code));
    public IEnumerable<DraftNews> NewsWithTechnique(string code) => News.Where(n => n.Analysis.Detected.Any(x => x.Code == code));

    /// <summary>Скільки разів техніку використано по днях у всіх джерелах разом.</summary>
    public IReadOnlyList<(DateOnly Day, int Count)> TechniqueTrend(string code, int days = 30)
    {
        var per = Sources.Select(s => Trend(s, days)).ToList();
        return Enumerable.Range(0, days).Select(i => (per[0][i].Day, per.Sum(t => t[i].Counts.GetValueOrDefault(code)))).ToList();
    }

    /// <summary>Сумарна кількість застосувань усіх технік у джерелі по днях (для порівняння джерел).</summary>
    public static IReadOnlyList<(DateOnly Day, int Count)> DailyTotal(DraftSource s, int days = 30) =>
        Trend(s, days).Select(d => (d.Day, d.Counts.Values.Sum())).ToList();

    public enum Period { Day, Week, Month }

    public static string PeriodTitle(Period p) => p switch { Period.Day => "День", Period.Week => "Тиждень", _ => "Місяць" };

    /// <summary>
    /// Ряд наративу за період: День — 24 точки по годинах, Тиждень — 7 по днях, Місяць — 30 по днях.
    /// Демо: детермінована генерація з різною тенденцією для різних наративів.
    /// </summary>
    public IReadOnlyList<(string Label, int Count)> NarrativeSeries(string code, Period p)
    {
        var n = p switch { Period.Day => 24, Period.Week => 7, _ => 30 };
        if (IsReal)
        {
            var hits = NewsWithNarrative(code).ToList();
            if (p == Period.Day)
            {
                var lastHour = new DateTime(Now.Year, Now.Month, Now.Day, Now.Hour, 0, 0);
                return Enumerable.Range(0, n).Select(i => lastHour.AddHours(i - n + 1))
                    .Select(h => (h.ToString("HH:00"), hits.Count(x => x.Date >= h && x.Date < h.AddHours(1)))).ToList();
            }
            var endDay = DateOnly.FromDateTime(Now);
            return Enumerable.Range(0, n).Select(i => endDay.AddDays(i - n + 1))
                .Select(d => (d.ToString("dd.MM"), hits.Count(x => DateOnly.FromDateTime(x.Date) == d))).ToList();
        }
        var rnd = new Random(code.Sum(c => c) * 31 + (int)p * 7);
        var weight = (p == Period.Day ? 0.4 : 1.0) * (0.6 + NewsWithNarrative(code).Count());
        var slope = ((code.Sum(c => c) % 5) - 2) / 4.0; // різні наративи — різна тенденція
        var end = new DateTime(2026, 10, 13, 18, 0, 0);
        return Enumerable.Range(0, n).Select(i =>
        {
            var label = p == Period.Day ? end.AddHours(i - n + 1).ToString("HH:00") : end.AddDays(i - n + 1).ToString("dd.MM");
            var trend = 1 + slope * (i / (double)(n - 1) - 0.5);
            return (label, Math.Max(0, (int)Math.Round(rnd.NextDouble() * weight * 2 * trend)));
        }).ToList();
    }

    /// <summary>Напрям тенденції: порівнюємо середнє останньої третини ряду з першою.</summary>
    public static int Direction(IReadOnlyList<(string Label, int Count)> s)
    {
        if (s.Count < 3) return 0;
        var k = Math.Max(1, s.Count / 3);
        double a = s.Take(k).Average(x => x.Count), b = s.TakeLast(k).Average(x => x.Count);
        return b > a * 1.2 + 0.2 ? 1 : b < a * 0.8 - 0.2 ? -1 : 0;
    }

    /// <summary>Скільки постів з наративом по днях (демо: детермінована генерація, сильніше в джерелах з переліків).</summary>
    public IReadOnlyList<(DateOnly Day, int Count)> NarrativeTrend(string code, int days = 30)
    {
        if (IsReal)
        {
            var end = DateOnly.FromDateTime(Now);
            var byDay = NewsWithNarrative(code).GroupBy(n => DateOnly.FromDateTime(n.Date)).ToDictionary(g => g.Key, g => g.Count());
            return Enumerable.Range(0, days).Select(i => end.AddDays(i - days + 1)).Select(d => (d, byDay.GetValueOrDefault(d))).ToList();
        }
        var rnd = new Random(code.Sum(c => c) * 31);
        var weight = 0.6 + NewsWithNarrative(code).Count();
        var start = new DateOnly(2026, 10, 13).AddDays(-days + 1);
        return Enumerable.Range(0, days).Select(d =>
            (start.AddDays(d), (int)Math.Round(rnd.NextDouble() * weight * (1.2 + Math.Sin(d / 5.0 + code.Length))))).ToList();
    }


    /// <summary>Реальний тренд: скільки постів з кожною виявленою технікою по днях (кінець — останній день даних).</summary>
    private IReadOnlyList<(DateOnly Day, IReadOnlyDictionary<string, int> Counts)> RealTrend(IEnumerable<DraftNews> news, int days)
    {
        var end = DateOnly.FromDateTime(Now);
        var byDay = news.GroupBy(n => DateOnly.FromDateTime(n.Date)).ToDictionary(g => g.Key, g => g.ToList());
        return Enumerable.Range(0, days).Select(i => end.AddDays(i - days + 1)).Select(d =>
        {
            var list = byDay.GetValueOrDefault(d) ?? [];
            IReadOnlyDictionary<string, int> counts = Technique.All.ToDictionary(t => t.Code,
                t => list.Count(n => n.Analysis.Detected.Any(x => x.Code == t.Code)));
            return (d, counts);
        }).ToList();
    }

    /// <summary>Тренд джерела: скільки разів кожну техніку використано по днях (демо: детермінована генерація).</summary>
    public static IReadOnlyList<(DateOnly Day, IReadOnlyDictionary<string, int> Counts)> Trend(DraftSource s, int days = 30)
    {
        if (_current is { IsReal: true } cur) return cur.RealTrend(cur.NewsOf(s), days);
        var rnd = new Random(s.Source.Handle.Sum(c => c)); // стабільне зерно: string.GetHashCode змінюється між запусками
        var intensity = 1 - s.Sqi.Value;
        var start = new DateOnly(2026, 10, 13).AddDays(-days + 1);
        return Enumerable.Range(0, days).Select(d =>
        {
            var counts = Technique.All.ToDictionary(t => t.Code, t =>
            {
                var wave = 1 + 0.5 * Math.Sin((d + t.Code.Length) / 4.0);
                return (int)Math.Round(rnd.NextDouble() * 6 * intensity * wave * (t.Code is "loaded_language" or "appeal_to_fear" or "fud" ? 1.6 : 0.8));
            });
            return (start.AddDays(d), (IReadOnlyDictionary<string, int>)counts);
        }).ToList();
    }
}
