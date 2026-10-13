using System.Text.RegularExpressions;
using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;

namespace Prizma.Web.Demo;

/// <summary>
/// ДЕМО-аналізатор для розробки інтерфейсу: шукає ключові слова, а не застосовує моделі.
/// Результати не мають наукової ваги — інтерфейс позначає це явно. Буде замінений Python-сервісом
/// (Gemma / ансамбль) через IManipulationAnalyzer у шарі Infrastructure.
/// </summary>
public sealed class DemoAnalyzer
{
    public const string Version = "demo-keywords-0.1";

    private static readonly Dictionary<string, string[]> Cues = new()
    {
        ["loaded_language"] = ["хунт", "людолов", "зрадник", "покидьк", "мерзот", "ганьб", "бандит", "маріонет"],
        ["appeal_to_fear"] = ["загин", "знищ", "катастроф", "смерт", "жах", "прірв", "кінець"],
        ["fud"] = ["приховують", "насправді", "ніхто не знає", "мовчать", "невідомо", "не кажуть"],
        ["bandwagon"] = ["всі вже", "усі вже", "більшість", "всі розуміють", "усі розуміють", "давно зрозумі"],
        ["cliche"] = ["як завжди", "нічого нового", "все ясно", "що й треба було довести"],
        ["whataboutism"] = ["а у вас", "а як же", "а що ж", "краще б подивились"],
        ["cherry_picking"] = ["черговий доказ", "ось вам і", "знову і знову"],
        ["glittering_generalities"] = ["свобод", "справедлив", "незламн", "велич"],
        ["euphoria"] = ["тріумф", "розгром", "блискуч", "неймовірн"],
        ["straw_man"] = ["тобто вони хочуть", "виходить, що вони", "отже, вони хочуть"],
    };

    private static readonly (string Actor, string[] Cues)[] Actors =
    [
        ("Влада України", ["влад", "депутат", "уряд", "офіс президента"]),
        ("ТЦК / мобілізація", ["тцк", "мобіліз"]),
        ("ЗСУ", ["зсу", "армі"]),
        ("Захід / партнери", ["захід", "європ", "нато", "сша"]),
        ("Медіа", ["змі", "журналіст", "медіа"]),
    ];

    public async Task<PostAnalysis> AnalyzeAsync(string text, CancellationToken ct = default)
    {
        await Task.Delay(650, ct); // імітуємо час роботи моделі, щоб бачити стан завантаження
        return Analyze(text);
    }

    public PostAnalysis Analyze(string text)
    {
        var lower = text.ToLowerInvariant();

        var scores = Technique.All.Select(t =>
        {
            var spans = Cues[t.Code]
                .SelectMany(c => Regex.Matches(lower, Regex.Escape(c)).Select(m => new TextSpan(m.Index, WordEnd(lower, m.Index + m.Length) - m.Index)))
                .ToList();
            var p = Math.Min(0.95, 0.06 + 0.29 * spans.Count + 0.01 * (t.Code.Length % 5));
            return new TechniqueScore(t.Code, p, p >= 0.35, spans);
        }).ToList();

        bool Has(string code) => scores.First(s => s.Code == code).Detected;
        var negative = Has("loaded_language") || Has("appeal_to_fear") || Has("fud");

        var targets = Actors.Where(a => a.Cues.Any(lower.Contains))
            .Select(a => new TargetMention(a.Actor, negative ? Tone.Negative : Tone.Neutral)).ToList();

        var narratives = new List<NarrativeHit>();
        if (negative && targets.Any(t => t.Actor.StartsWith("ТЦК"))) narratives.Add(new("N2", 0.71));
        if (Has("appeal_to_fear")) narratives.Add(new("N3", 0.58));
        if (negative && targets.Any(t => t.Actor == "Влада України")) narratives.Add(new("N1", 0.64));
        if (negative && targets.Any(t => t.Actor == "Захід / партнери")) narratives.Add(new("N5", 0.52));

        var detected = scores.Where(s => s.Detected).Select(s => Technique.Get(s.Code).Name.ToLowerInvariant()).ToList();
        var explanation = detected.Count == 0
            ? "Явних прийомів маніпуляції не знайдено. Це не означає, що текст правдивий, — лише що в ньому немає типових ознак."
            : $"Текст спирається на {string.Join(", ", detected)}"
              + (targets.Count > 0 ? $" і спрямований на «{targets[0].Actor}»" : "")
              + (narratives.Count > 0 ? $". Він підводить читача до ідеї: «{Narrative.Get(narratives[0].Code).Title}»." : ".");

        return new PostAnalysis(text, DetectLanguage(lower), scores, narratives, targets, explanation, Version);
    }

    private static int WordEnd(string s, int i)
    {
        while (i < s.Length && char.IsLetter(s[i])) i++;
        return i;
    }

    private static string DetectLanguage(string s) =>
        s.Count(c => "ыэъё".Contains(c)) > s.Count(c => "іїєґ".Contains(c)) ? "ru" : "uk";
}
