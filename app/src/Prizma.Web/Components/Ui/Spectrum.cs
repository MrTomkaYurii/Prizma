namespace Prizma.Web.Components.Ui;

/// <summary>
/// Спектр ПРИЗМИ: як призма розкладає біле світло на кольори, так застосунок розкладає текст на техніки маніпуляції.
/// Порядок — від теплих (емоційний тиск, страх) через штучний позитив і соціальний тиск до холодних (спотворення
/// аргументації). Колір техніки однаковий скрізь: шкали, підсвітка, легенди, лінії трендів.
/// </summary>
public static class Spectrum
{
    public sealed record Band(string Code, string Color, string Family);

    public static readonly IReadOnlyList<Band> Bands =
    [
        new("appeal_to_fear", "#FF3B30", "Емоційний тиск"),
        new("fud", "#FF6A2B", "Емоційний тиск"),
        new("loaded_language", "#FF9F1C", "Емоційний тиск"),
        new("euphoria", "#FFD400", "Штучний позитив"),
        new("glittering_generalities", "#C6E33A", "Штучний позитив"),
        new("bandwagon", "#3DDC84", "Соціальний тиск і штампи"),
        new("cliche", "#2EC4B6", "Соціальний тиск і штампи"),
        new("cherry_picking", "#3A9BFF", "Спотворення аргументації"),
        new("whataboutism", "#6B73FF", "Спотворення аргументації"),
        new("straw_man", "#A76BFF", "Спотворення аргументації"),
    ];

    private static readonly Dictionary<string, Band> ByCode = Bands.ToDictionary(b => b.Code);

    public static string Color(string code) => ByCode.TryGetValue(code, out var b) ? b.Color : "#8A8A85";

    /// <summary>CSS-градієнт усього спектра (для фірмової смуги й логотипа).</summary>
    public static string Gradient(string direction = "90deg") =>
        $"linear-gradient({direction}, {string.Join(", ", Bands.Select(b => b.Color))})";
}
