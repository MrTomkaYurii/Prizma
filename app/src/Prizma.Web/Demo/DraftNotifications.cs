namespace Prizma.Web.Demo;

/// <summary>Сповіщення: kind — spike (сплеск техніки у джерелі), narrative (новий наратив), reply (відповідь), source (статус власного джерела).</summary>
public sealed class DraftNotification(string id, string kind, string title, string text, string link, DateTime date)
{
    public string Id { get; } = id;
    public string Kind { get; } = kind;
    public string Title { get; } = title;
    public string Text { get; } = text;
    public string Link { get; } = link;
    public DateTime Date { get; } = date;
    public bool Read { get; set; }
}

/// <summary>ЧЕРНЕТКА сповіщень користувача (scoped). У робочій версії їх генерує фоновий аналіз за підписками.</summary>
public sealed class DraftNotifications
{
    private readonly List<DraftNotification> _items =
    [
        new("a1", "spike", "Сплеск апеляції до страху", "«Інсайдер Z»: за добу 9 постів з апеляцією до страху — утричі більше за звичне.", "sources/insider_z", new DateTime(2026, 10, 13, 17, 40, 0)),
        new("a2", "narrative", "Наратив набирає обертів", "N2 «Мобілізація і ТЦК» — у 4 джерелах за останні 6 годин.", "narratives/N2", new DateTime(2026, 10, 13, 16, 10, 0)),
        new("a3", "reply", "Нове в обговоренні", "Олена К. прокоментувала новину з вашої добірки «Для статті про мобілізацію».", "news/n1", new DateTime(2026, 10, 13, 16, 40, 0)),
        new("a4", "source", "Джерело на збиранні", "https://t.me/example_regional_news — почато збір постів. Перший SQI — орієнтовно за 2 тижні.", "me/sources", new DateTime(2026, 10, 12, 15, 0, 0)) { Read = true },
    ];

    public static readonly (string Kind, string Title, string Hint)[] Kinds =
    [
        ("spike", "Сплеск технік", "у джерелі, за яким я стежу, різко зросла частота техніки"),
        ("narrative", "Наративи", "новий або посилений наратив у кількох джерелах"),
        ("reply", "Обговорення", "нові коментарі під новинами з моїх добірок"),
        ("source", "Мої джерела", "зміна статусу власних джерел"),
    ];

    public event Action? Changed;

    public DraftNotifications(DraftData data)
    {
        if (!data.IsReal) return;
        _items.Clear();
        _items.AddRange(FromData(data));
    }

    /// <summary>
    /// Сповіщення з реальних даних: сплеск техніки в джерелі (за останню добу ≥ 5 постів з технікою і ≥ 2,5× від
    /// середнього за попередні дні) і наратив, що набирає обертів (≥ 3 джерела за добу і ≥ 2× від середнього).
    /// </summary>
    private static IEnumerable<DraftNotification> FromData(DraftData data)
    {
        var dayAgo = data.Now.AddHours(-24);
        var monthAgo = data.Now.AddDays(-30);
        var list = new List<DraftNotification>();
        foreach (var s in data.Sources)
        {
            var news = data.NewsOf(s).Where(n => n.Date >= monthAgo).ToList();
            var prevDays = Math.Max(1, (dayAgo - (news.Count > 0 ? news.Min(n => n.Date) : dayAgo)).TotalDays);
            foreach (var t in Prizma.Domain.Catalog.Technique.All)
            {
                var last = news.Count(n => n.Date >= dayAgo && n.Analysis.Detected.Any(d => d.Code == t.Code));
                var avg = news.Count(n => n.Date < dayAgo && n.Analysis.Detected.Any(d => d.Code == t.Code)) / prevDays;
                if (last >= 5 && last >= 2.5 * Math.Max(avg, 0.5))
                    list.Add(new($"spike-{s.Source.Handle}-{t.Code}", "spike", $"Сплеск: {t.Name.ToLowerInvariant()}",
                        $"«{s.Source.Title}»: за добу {last} постів з технікою — у {last / Math.Max(avg, 0.5):0.#} раза більше за звичне.",
                        $"sources/{s.Source.Handle}", data.Now));
            }
        }
        foreach (var n in Prizma.Domain.Catalog.Narrative.All)
        {
            var hits = data.NewsWithNarrative(n.Code).Where(x => x.Date >= monthAgo).ToList();
            var last = hits.Where(x => x.Date >= dayAgo).ToList();
            var avg = hits.Count(x => x.Date < dayAgo) / 29.0;
            var srcs = last.Select(x => x.SourceHandle).Distinct().Count();
            if (srcs >= 3 && last.Count >= 2 * Math.Max(avg, 1))
                list.Add(new($"narr-{n.Code}", "narrative", "Наратив набирає обертів",
                    $"{n.Code} «{n.Title}» — {last.Count} постів у {srcs} джерелах за добу (звичайно ≈ {avg:0.#}).",
                    $"narratives/{n.Code}", data.Now));
        }
        return list.OrderByDescending(x => x.Kind == "narrative").Take(12);
    }

    public IReadOnlyList<DraftNotification> Items(ISet<string> kinds) => _items.Where(i => kinds.Contains(i.Kind)).OrderByDescending(i => i.Date).ToList();
    public int Unread(ISet<string> kinds) => _items.Count(i => !i.Read && kinds.Contains(i.Kind));

    public void MarkRead(DraftNotification n) { n.Read = true; Changed?.Invoke(); }
    public void MarkAllRead() { _items.ForEach(i => i.Read = true); Changed?.Invoke(); }
}
