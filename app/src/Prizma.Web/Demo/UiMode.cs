using Microsoft.AspNetCore.Components;

namespace Prizma.Web.Demo;

/// <summary>
/// Режим інтерфейсу (перемикач у шапці): «Простий» — для пересічного відвідувача (числа 0–100, людські назви,
/// висновки словами, пояснення), «Аналітик» — додатково розширені показники (інтервали, SQI-E, k3, t₀ / Δt,
/// ймовірності всіх технік, версії моделей). Код режиму — у параметрі адреси <c>?mode=</c> (посилання відкриються
/// в тому самому режимі) і запам'ятовується. За замовчуванням — простий.
/// </summary>
public sealed class UiMode(NavigationManager nav)
{
    public const string Simple = "simple";
    public const string AnalystCode = "analyst";

    private string? _code;

    public string Code
    {
        get
        {
            var q = Microsoft.AspNetCore.WebUtilities.QueryHelpers.ParseQuery(new Uri(nav.Uri).Query).TryGetValue("mode", out var v) ? v.ToString() : null;
            if (q is Simple or AnalystCode) _code = q;
            return _code ??= LocalStore.Load("ui_mode", () => Simple) is AnalystCode ? AnalystCode : Simple;
        }
    }

    public bool Analyst => Code == AnalystCode;

    /// <summary>Перемкнути режим: запам'ятати й перезавантажити сторінку (усі блоки перебудуються).</summary>
    public void Set(bool analyst)
    {
        var code = analyst ? AnalystCode : Simple;
        if (code == Code) return;
        _code = code;
        LocalStore.Save("ui_mode", code);
        nav.NavigateTo(nav.GetUriWithQueryParameter("mode", code), forceLoad: true, replace: true);
    }
}
