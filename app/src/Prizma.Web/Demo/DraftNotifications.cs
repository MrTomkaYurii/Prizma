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

    public IReadOnlyList<DraftNotification> Items(ISet<string> kinds) => _items.Where(i => kinds.Contains(i.Kind)).OrderByDescending(i => i.Date).ToList();
    public int Unread(ISet<string> kinds) => _items.Count(i => !i.Read && kinds.Contains(i.Kind));

    public void MarkRead(DraftNotification n) { n.Read = true; Changed?.Invoke(); }
    public void MarkAllRead() { _items.ForEach(i => i.Read = true); Changed?.Invoke(); }
}
