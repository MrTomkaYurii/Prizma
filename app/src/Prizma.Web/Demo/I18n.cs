using System.Collections.Concurrent;
using System.Text.Json;

namespace Prizma.Web.Demo;

/// <summary>
/// Переклад інтерфейсу. Ключ — сама українська фраза (як у gettext): у розмітці <c>@L["Джерела"]</c>, переклади —
/// у <c>i18n/en.json</c> («українською» → «англійською»). Немає перекладу — показуємо українську й запам'ятовуємо
/// ключ (список — <c>/dev/i18n-missing</c> у режимі розробки), тож нові написи не ламають інтерфейс.
/// Переклад постів і статей — окремо (модель перекладу в сервісі), тут лише написи застосунку й довідники.
/// </summary>
public static class I18n
{
    private static IReadOnlyDictionary<string, string> _en = new Dictionary<string, string>();
    public static readonly ConcurrentDictionary<string, byte> Missing = new();

    public static void Load(string contentRoot)
    {
        var path = Path.Combine(contentRoot, "i18n", "en.json");
        if (File.Exists(path))
            _en = JsonSerializer.Deserialize<Dictionary<string, string>>(File.ReadAllText(path)) ?? new();
    }

    public static int Count => _en.Count;

    public static string En(string uk)
    {
        if (string.IsNullOrWhiteSpace(uk)) return uk;
        if (_en.TryGetValue(uk, out var en) && en.Length > 0) return en;
        var t = uk.Trim();
        if (t.Length != uk.Length && _en.TryGetValue(t, out en) && en.Length > 0) return uk.Replace(t, en);
        if (!HasCyrillic(uk)) return uk;
        // складений підпис «A · B · C» — перекладаємо частини окремо
        if (uk.Contains(" · "))
        {
            var parts = uk.Split(" · ");
            var tr = parts.Select(p => En(p)).ToArray();
            if (!tr.SequenceEqual(parts)) return string.Join(" · ", tr);
        }
        // підпис з числами: «58 постів за 30 днів» → шаблон «{0} постів за {1} днів»
        var nums = new List<string>();
        var tpl = Number.Replace(uk, m => { nums.Add(m.Value); return "{" + (nums.Count - 1) + "}"; });
        if (nums.Count > 0 && _en.TryGetValue(tpl, out en) && en.Length > 0)
            return string.Format(en, nums.ToArray<object>());
        Missing.TryAdd(nums.Count > 0 ? tpl : uk, 0);
        return uk;
    }

    /// <summary>Число в підписі: «1 234», «89,7», «57%», «04.10.2026».</summary>
    private static readonly System.Text.RegularExpressions.Regex Number =
        new(@"\d+(?:[   ,.]\d+)*%?", System.Text.RegularExpressions.RegexOptions.Compiled);

    private static bool HasCyrillic(string s) => s.Any(c => c is >= 'Ѐ' and <= 'ӿ');
}
