using Microsoft.AspNetCore.Components;

namespace Prizma.Web.Demo;

/// <summary>
/// Один період для всього застосунку (перемикач у верхній панелі): «сьогодні», 2 / 7 / 30 днів або свій діапазон.
/// Код періоду — у параметрі адреси <c>?p=</c> (посилання відкриються з тим самим періодом) і запам'ятовується.
/// Кінець періоду — останній пост у даних (у живому режимі це «зараз»).
/// Коди: <c>today</c>, <c>2d</c>, <c>7d</c>, <c>30d</c>, <c>all</c>, свій — <c>20261001-20261010</c>.
/// </summary>
public sealed class PeriodState(NavigationManager nav, DraftData data)
{
    public const string Default = "7d";
    public static readonly (string Code, string Title)[] Presets = [("today", "Сьогодні"), ("2d", "2 дні"), ("7d", "7 днів"), ("30d", "30 днів")];

    private string? _code;

    /// <summary>Поточний код: з адреси, інакше останній обраний, інакше 7 днів.</summary>
    public string Code
    {
        get
        {
            var p = Microsoft.AspNetCore.WebUtilities.QueryHelpers.ParseQuery(new Uri(nav.Uri).Query).TryGetValue("p", out var v) ? v.ToString() : null;
            if (p is not null && Parse(p) is not null) _code = p;
            return _code ??= data.IsReal ? LocalStore.Load("period", () => Default) : "all";
        }
    }

    /// <summary>Перший і останній дні, за які є дані (межі повзунка).</summary>
    public (DateOnly First, DateOnly Last) Bounds =>
        data.News.Count == 0 ? (DateOnly.FromDateTime(data.Now), DateOnly.FromDateTime(data.Now))
            : (DateOnly.FromDateTime(data.News.Min(n => n.Date)), DateOnly.FromDateTime(data.Now));

    public (DateTime From, DateTime To) Range => Parse(Code) ?? Parse(Default)!.Value;

    private (DateTime, DateTime)? Parse(string code)
    {
        var now = data.Now;
        var end = now.AddMinutes(1);
        return code switch
        {
            "today" => (now.Date, end),
            "2d" => (now.AddDays(-2), end),
            "7d" => (now.AddDays(-7), end),
            "30d" => (now.AddDays(-30), end),
            "all" => (DateTime.MinValue, DateTime.MaxValue),
            _ when code.Length == 17 && code[8] == '-'
                   && DateOnly.TryParseExact(code[..8], "yyyyMMdd", out var a) && DateOnly.TryParseExact(code[9..], "yyyyMMdd", out var b)
                   && a <= b => (a.ToDateTime(TimeOnly.MinValue), b.ToDateTime(TimeOnly.MaxValue)),
            _ => null,
        };
    }

    public bool IsCustom => Code.Length == 17;

    /// <summary>Підпис для заголовків: «за 7 днів», «сьогодні», «01.10–05.10».</summary>
    public string Title => Code switch
    {
        "today" => "сьогодні",
        "2d" => "за 2 дні",
        "7d" => "за 7 днів",
        "30d" => "за 30 днів",
        "all" => "за весь період",
        _ => $"{Range.From:dd.MM}–{Range.To:dd.MM}",
    };

    public bool Contains(DateTime d) { var (f, t) = Range; return d >= f && d <= t; }

    public IEnumerable<DraftNews> Filter(IEnumerable<DraftNews> news)
    {
        var (f, t) = Range;
        return news.Where(n => n.Date >= f && n.Date <= t);
    }

    public static string Custom(DateOnly from, DateOnly to) => $"{from:yyyyMMdd}-{to:yyyyMMdd}";

    /// <summary>Обрати період: запам'ятати й оновити адресу (сторінка перерахує дані).</summary>
    public void Set(string code)
    {
        if (Parse(code) is null) return;
        _code = code;
        LocalStore.Save("period", code);
        nav.NavigateTo(nav.GetUriWithQueryParameter("p", code), forceLoad: true, replace: true);
    }
}
