namespace Prizma.Web.Demo;

public enum CommentState { Visible, Hidden }

public sealed class DraftComment(string id, string newsId, string userId, string author, string? avatar, string initials, string text, DateTime date)
{
    public string Id { get; } = id;
    public string NewsId { get; } = newsId;
    public string UserId { get; } = userId;
    public string Author { get; } = author;
    public string? AvatarDataUrl { get; } = avatar;
    public string Initials { get; } = initials;
    public string Text { get; } = text;
    public DateTime Date { get; } = date;
    public CommentState State { get; set; } = CommentState.Visible;
    public List<string> Reports { get; } = [];
}

/// <summary>
/// ЧЕРНЕТКА обговорень під новинами: спільна для всіх відвідувачів (singleton), у пам'яті.
/// Скарги на коментарі потрапляють до модератора. У робочій версії — БД, антиспам, ліміт частоти.
/// </summary>
public sealed class DraftComments
{
    public const int MaxLength = 2000;

    private readonly object _lock = new();
    private readonly List<DraftComment> _all =
    [
        new("c1", "n1", "seed-1", "Олена К.", null, "ОК", "Фото з цієї новини я бачила ще навесні — добре, що ПРИЗМА це показує.", new DateTime(2026, 10, 13, 16, 40, 0)),
        new("c2", "n1", "seed-2", "Максим", null, "М", "Цікаво, що «людолови» підсвічено як емоційну лексику. Це окрема техніка в таксономії?", new DateTime(2026, 10, 13, 17, 5, 0)),
        new("c3", "n8", "seed-3", "Ігор", null, "І", "Класичне «а у вас» — жодної відповіді по суті.", new DateTime(2026, 10, 13, 15, 12, 0)),
        new("c4", "n1", "seed-4", "anon_777", null, "A", "ВСЕ ЦЕ ФЕЙК!!! переходьте в мій канал t.me/xxxx", new DateTime(2026, 10, 13, 17, 30, 0)),
    ];

    public DraftComments(DraftData data)
    {
        if (data.IsReal) { _all.Clear(); return; }  // на реальних даних — без вигаданих коментарів
        _all[3].Reports.AddRange(["seed-1", "seed-2"]);
    }

    public event Action<string>? Added;
    public event Action? Moderated;

    public IReadOnlyList<DraftComment> For(string newsId)
    {
        lock (_lock) return _all.Where(c => c.NewsId == newsId && c.State == CommentState.Visible).OrderBy(c => c.Date).ToList();
    }

    public IReadOnlyList<DraftComment> ByUser(string userId)
    {
        lock (_lock) return _all.Where(c => c.UserId == userId).OrderByDescending(c => c.Date).ToList();
    }

    /// <summary>Для модератора: на які коментарі скаржились (і ще не приховані) — першими.</summary>
    public IReadOnlyList<DraftComment> ForModeration()
    {
        lock (_lock) return _all.OrderByDescending(c => c.Reports.Count).ThenByDescending(c => c.Date).ToList();
    }

    public void Add(string newsId, DraftUser user, string text)
    {
        var t = text.Trim();
        if (t.Length == 0) return;
        if (t.Length > MaxLength) t = t[..MaxLength];
        lock (_lock)
            _all.Add(new(Guid.NewGuid().ToString("N"), newsId, user.Id, user.Name, user.AvatarDataUrl, user.Initials, t, DateTime.Now));
        Added?.Invoke(newsId);
    }

    public void Report(DraftComment c, string userId)
    {
        lock (_lock) { if (!c.Reports.Contains(userId)) c.Reports.Add(userId); }
        Moderated?.Invoke();
    }

    public void SetState(DraftComment c, CommentState s)
    {
        c.State = s;
        if (s == CommentState.Visible) c.Reports.Clear();
        Moderated?.Invoke();
        Added?.Invoke(c.NewsId);
    }
}
