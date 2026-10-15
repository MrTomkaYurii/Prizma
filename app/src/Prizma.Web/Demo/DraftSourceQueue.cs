namespace Prizma.Web.Demo;

public enum CustomSourceStatus { Queued, Collecting, Ready, Rejected }

/// <summary>Заявка на нове джерело від користувача: адміністратор схвалює (почати збір) або відхиляє.</summary>
public sealed class CustomSource(string address, string userId, string userName, DateTime addedAt, CustomSourceStatus status)
{
    public string Address { get; } = address;
    public string UserId { get; } = userId;
    public string UserName { get; } = userName;
    public DateTime AddedAt { get; } = addedAt;
    public CustomSourceStatus Status { get; set; } = status;
    public string? RejectReason { get; set; }
}

/// <summary>ЧЕРНЕТКА спільної черги власних джерел (singleton): її бачить модератор, свої заявки — користувач.</summary>
public sealed class DraftSourceQueue
{
    public DraftSourceQueue(DraftData data) { if (data.IsReal) _items.Clear(); }

    private readonly object _lock = new();
    private readonly List<CustomSource> _items =
    [
        new("https://t.me/example_regional_news", "seed-1", "Олена К.", new DateTime(2026, 10, 12, 14, 20, 0), CustomSourceStatus.Queued),
        new("https://example-city-news.ua", "seed-2", "Максим", new DateTime(2026, 10, 11, 9, 5, 0), CustomSourceStatus.Collecting),
    ];

    public event Action? Changed;

    public IReadOnlyList<CustomSource> All { get { lock (_lock) return _items.OrderByDescending(i => i.AddedAt).ToList(); } }
    public IReadOnlyList<CustomSource> Of(string userId) { lock (_lock) return _items.Where(i => i.UserId == userId).OrderByDescending(i => i.AddedAt).ToList(); }
    public bool Exists(string address) { lock (_lock) return _items.Any(i => i.Address.Equals(address, StringComparison.OrdinalIgnoreCase)); }

    public void Add(CustomSource s) { lock (_lock) _items.Add(s); Changed?.Invoke(); }
    public void Remove(CustomSource s) { lock (_lock) _items.Remove(s); Changed?.Invoke(); }

    public void SetStatus(CustomSource s, CustomSourceStatus status, string? reason = null)
    {
        s.Status = status;
        s.RejectReason = reason;
        Changed?.Invoke();
    }
}
