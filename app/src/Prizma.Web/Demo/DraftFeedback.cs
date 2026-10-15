namespace Prizma.Web.Demo;

/// <summary>Тип помилки моделі: хибне спрацювання (техніки немає) або пропуск (техніку не знайдено).</summary>
public enum FeedbackKind { FalsePositive, Missed }

/// <summary>Відгук користувача про помилку моделі на конкретній новині.</summary>
public sealed record ModelFeedback(string Id, string NewsId, string Technique, FeedbackKind Kind, string? Comment,
    string UserId, string ModelVersion, DateTime Date);

/// <summary>
/// ЧЕРНЕТКА зворотного зв'язку про помилки моделі (singleton). У робочій версії — таблиця в БД; агреговані відгуки
/// йдуть в аналіз помилок (розділ диплома) і, після перевірки автором, у дані для донавчання.
/// </summary>
public sealed class DraftFeedback
{
    public DraftFeedback(DraftData data)
    {
        if (!data.IsReal) return;
        _persist = true;
        _all.Clear();
        _all.AddRange(LocalStore.Load("feedback", () => new List<ModelFeedback>()));
    }

    private bool _persist;
    private void Save() { if (_persist) lock (_lock) LocalStore.Save("feedback", _all); }

    private readonly object _lock = new();
    private readonly List<ModelFeedback> _all =
    [
        new("f1", "n2", "loaded_language", FeedbackKind.FalsePositive, "Офіційне роз'яснення, емоційних слів немає.", "seed-1", DemoAnalyzer.Version, new DateTime(2026, 10, 13, 15, 0, 0)),
        new("f2", "n1", "straw_man", FeedbackKind.Missed, "«це не мобілізація, а знищення народу» — спотворення позиції.", "seed-2", DemoAnalyzer.Version, new DateTime(2026, 10, 13, 16, 20, 0)),
        new("f3", "n14", "cherry_picking", FeedbackKind.Missed, null, "seed-3", DemoAnalyzer.Version, new DateTime(2026, 10, 13, 17, 2, 0)),
    ];

    public event Action? Changed;

    public IReadOnlyList<ModelFeedback> All { get { lock (_lock) return _all.OrderByDescending(f => f.Date).ToList(); } }

    public IReadOnlyList<ModelFeedback> For(string newsId, string userId)
    {
        lock (_lock) return _all.Where(f => f.NewsId == newsId && f.UserId == userId).ToList();
    }

    public void Add(string newsId, string technique, FeedbackKind kind, string? comment, string userId, string modelVersion)
    {
        lock (_lock)
        {
            _all.RemoveAll(f => f.NewsId == newsId && f.UserId == userId && f.Technique == technique);
            _all.Add(new(Guid.NewGuid().ToString("N"), newsId, technique, kind, string.IsNullOrWhiteSpace(comment) ? null : comment.Trim(),
                userId, modelVersion, DateTime.Now));
        }
        Save();
        Changed?.Invoke();
    }

    public void Remove(string newsId, string technique, string userId)
    {
        lock (_lock) _all.RemoveAll(f => f.NewsId == newsId && f.UserId == userId && f.Technique == technique);
        Save();
        Changed?.Invoke();
    }
}
