namespace Prizma.Web.Demo;

/// <summary>
/// ЧЕРНЕТКА закладок і добірок: живе в пам'яті сеансу. У MVP — збереження в БД для акаунта користувача
/// (спосіб входу ще не обрано).
/// </summary>
public sealed class DraftCollections
{
    public const string Bookmarks = "Закладки";

    private Dictionary<string, List<string>> _sets = new()
    {
        [Bookmarks] = [],
        ["Для статті про мобілізацію"] = ["n1", "n3"],
    };

    public event Action? Changed;

    public DraftCollections(DraftData data)
    {
        if (!data.IsReal) return;
        _persist = true;
        _sets = LocalStore.Load("collections", () => new Dictionary<string, List<string>> { [Bookmarks] = [] });
        _sets.TryAdd(Bookmarks, []);
    }

    private bool _persist;
    private void Save() { if (_persist) LocalStore.Save("collections", _sets); }

    public IEnumerable<string> Names => _sets.Keys;
    public IReadOnlyList<string> Items(string name) => _sets.TryGetValue(name, out var l) ? l : [];
    public bool IsIn(string name, string newsId) => Items(name).Contains(newsId);

    public void Toggle(string name, string newsId)
    {
        var l = _sets[name];
        if (!l.Remove(newsId)) l.Insert(0, newsId);
        Save();
        Changed?.Invoke();
    }

    public void Create(string name)
    {
        if (!string.IsNullOrWhiteSpace(name)) _sets.TryAdd(name.Trim(), []);
        Save();
        Changed?.Invoke();
    }
}
