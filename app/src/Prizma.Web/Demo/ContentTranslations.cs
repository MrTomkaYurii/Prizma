using System.Collections.Concurrent;
using Prizma.Domain.Analysis;
using Prizma.Infrastructure.ModelService;

namespace Prizma.Web.Demo;

/// <summary>
/// Переклад заголовка й тексту новини для англомовного інтерфейсу — на вимогу, коли новину відкрили.
/// Перекладає сервіс моделей (NLLB-200, локально, без платних API; речення кешуються в SQLite на боці сервісу),
/// тут — ще й кеш у пам'яті застосунку. Оцінки — завжди на оригіналі; підсвітку переносимо на переклад
/// за відповідністю речень: фраза-оригінал → усе речення перекладу, у якому вона опинилась (наближено).
/// Короткі тексти на сторінках (<see cref="Title"/>, компонент Ui/TrTitle): заголовки в стрічках, назви й ключові слова
/// тем, твердження фактчекерів, цитати-приклади, коментарі. Запити за ~40 мс збираються в пакет — один POST /translate
/// на сторінку (до 50 текстів / 20 000 знаків за запит); готові — подія <see cref="TitlesChanged"/>.
/// Живий конвеєр перекладає нове наперед (заголовки й тексти постів і статей, твердження спростувань), тож сервіс
/// зазвичай відповідає з кешу речень.
/// </summary>
public sealed class ContentTranslations(ModelServiceClient service, ILogger<ContentTranslations> log)
{
    /// <param name="Analysis">Та сама картка поста, але з текстом перекладу й перенесеною підсвіткою.</param>
    /// <param name="Text">Текст перекладу; <paramref name="Segments"/> — відповідність речень (щоб перенести й уточнену підсвітку).</param>
    public sealed record Translated(string Title, PostAnalysis Analysis, string Text = "", IReadOnlyList<int[]>? Segments = null);

    private readonly ConcurrentDictionary<string, Translated> _cache = new();

    public Translated? Cached(string newsId) => _cache.GetValueOrDefault(newsId);

    /// <summary>null — сервіс моделей недоступний (показуємо оригінал).</summary>
    public async Task<Translated?> GetAsync(DraftNews n, CancellationToken ct = default)
    {
        if (_cache.TryGetValue(n.Id, out var t)) return t;
        var r = await service.TranslateAsync([n.Title, n.Analysis.Text], "en", ct);
        if (r is not { Texts.Length: 2 }) return null;
        _titles[n.Id] = r.Texts[0];
        var segs = r.Segments.ElementAtOrDefault(1) ?? [];
        return _cache[n.Id] = new Translated(r.Texts[0], Project(n.Analysis, r.Texts[1], segs), r.Texts[1], segs);
    }

    // ---- Короткі тексти на сторінках: ключ — id новини, "topic:id", "claim:id" або "t:" + сам текст ----
    // малі пакети: коли відеопам'ять зайнята іншими моделями, великий пакет не встигає за тайм-аут клієнта (120 с)
    private const int Batch = 20, BatchChars = 8_000;  // межа сервісу — 50 текстів і 60 000 знаків
    private readonly ConcurrentDictionary<string, string> _titles = new();
    private readonly ConcurrentDictionary<string, string> _pending = new();
    private readonly SemaphoreSlim _flush = new(1, 1);
    private int _scheduled;
    private DateTime _downUntil;

    /// <summary>Нові переклади заголовків готові (ключі) — рядки стрічок перемальовуються.</summary>
    public event Action<IReadOnlyCollection<string>>? TitlesChanged;

    /// <summary>Перекладений заголовок або null (тоді показуємо оригінал; переклад поставлено в чергу).</summary>
    public string? Title(string key, string original)
    {
        if (_titles.TryGetValue(key, out var t)) return t;
        if (string.IsNullOrWhiteSpace(original) || DateTime.UtcNow < _downUntil) return null;
        _pending.TryAdd(key, original);
        if (Interlocked.Exchange(ref _scheduled, 1) == 0) _ = FlushAsync();
        return null;
    }

    public string? PeekTitle(string key) => _titles.GetValueOrDefault(key);

    private async Task FlushAsync()
    {
        await Task.Delay(40);                 // зібрати заголовки всієї сторінки в один пакет
        await _flush.WaitAsync();
        try
        {
            Interlocked.Exchange(ref _scheduled, 0);
            while (!_pending.IsEmpty)
            {
                var part = new List<KeyValuePair<string, string>>();
                var chars = 0;
                foreach (var kv in _pending)
                {
                    if (part.Count == Batch || (part.Count > 0 && chars + kv.Value.Length > BatchChars)) break;
                    part.Add(kv); chars += kv.Value.Length;
                }
                foreach (var kv in part) _pending.TryRemove(kv.Key, out _);
                var r = await service.TranslateAsync(part.Select(kv => kv.Value).ToList(), "en");
                if (r is null || r.Texts.Length != part.Count)
                {
                    _downUntil = DateTime.UtcNow.AddMinutes(1);  // сервіс недоступний — не смикаємо його з кожного рядка
                    _pending.Clear();
                    log.LogInformation("Переклад заголовків недоступний; показуємо оригінал");
                    return;
                }
                for (var i = 0; i < part.Count; i++) _titles[part[i].Key] = r.Texts[i];
                TitlesChanged?.Invoke(part.Select(kv => kv.Key).ToList());
            }
        }
        finally { _flush.Release(); }
    }

    /// <summary>Перенести фрагменти й докази технік на переклад: кожен фрагмент → речення перекладу, з якими він перетинається.</summary>
    public static PostAnalysis Project(PostAnalysis a, string text, IReadOnlyList<int[]> segs)
    {
        TextSpan? Map(TextSpan sp)
        {
            var hit = segs.Where(s => s.Length == 4 && s[0] < sp.End && sp.Start < s[1]).ToList();
            if (hit.Count == 0) return null;
            var from = hit.Min(s => s[2]);
            var to = Math.Min(hit.Max(s => s[3]), text.Length);
            return to > from ? new TextSpan(from, to - from) : null;
        }

        IReadOnlyList<TextSpan> MapAll(IEnumerable<TextSpan> spans) =>
            spans.Select(Map).OfType<TextSpan>().Distinct().ToList();

        return a with
        {
            Text = text,
            Techniques = a.Techniques.Select(t => t with { Evidence = MapAll(t.Evidence) }).ToList(),
            Fragments = MapAll(a.Fragments),
        };
    }
}
