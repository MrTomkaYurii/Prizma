using System.Text.Json;
using System.Text.RegularExpressions;
using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;

namespace Prizma.Infrastructure.ModelService;

/// <summary>
/// Перетворює сирі JSON-виходи моделей ПРИЗМИ (Gemma 2-2B + LoRA, span-модель, XLM-R 5-fold ансамбль)
/// у доменну сутність <see cref="PostAnalysis"/>, а також містить резервний локальний евристичний аналізатор.
/// </summary>
public static class PostAnalysisMapper
{
    public const string HeuristicVersion = "demo-keywords-0.1";

    private static readonly Dictionary<string, string> Langs = new()
    {
        ["uk"] = "uk",
        ["ru"] = "ru",
    };

    private static readonly Dictionary<string, string[]> HeuristicCues = new()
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

    private static readonly (string Actor, string[] Cues)[] HeuristicActors =
    [
        ("Влада України", ["влад", "депутат", "уряд", "офіс президента"]),
        ("ТЦК / мобілізація", ["тцк", "мобіліз"]),
        ("ЗСУ", ["зсу", "армі"]),
        ("Захід / партнери", ["захід", "європ", "нато", "сша"]),
        ("Медіа", ["змі", "журналіст", "медіа"]),
    ];

    public static PostAnalysis ToDomain(
        string text,
        string lang,
        IReadOnlyDictionary<string, double> probs,
        IEnumerable<string> detectedCodes,
        JsonElement spans,
        double? relevantP,
        JsonElement narrJson,
        JsonElement targetsJson,
        string modelVersion)
    {
        var detected = detectedCodes.ToHashSet();
        var byCode = new Dictionary<string, List<TextSpan>>();
        var fragments = new List<TextSpan>();

        if (spans.ValueKind == JsonValueKind.Array)
        {
            foreach (var sp in spans.EnumerateArray())
            {
                if (sp.ValueKind != JsonValueKind.Array || sp.GetArrayLength() < 2) continue;
                int a = sp[0].GetInt32(), b = sp[1].GetInt32();
                if (b <= a) continue;
                var code = sp.GetArrayLength() > 2 ? sp[2].GetString() : null;
                if (!string.IsNullOrEmpty(code) && detected.Contains(code))
                    (byCode.TryGetValue(code, out var l) ? l : byCode[code] = []).Add(new TextSpan(a, b - a));
                else
                    fragments.Add(new TextSpan(a, b - a));
            }
        }

        var techniques = probs
            .Select(kv => new TechniqueScore(kv.Key, kv.Value, detected.Contains(kv.Key), byCode.GetValueOrDefault(kv.Key) ?? []))
            .ToList();

        var narratives = new List<NarrativeHit>();
        var targets = new List<TargetMention>();
        if (relevantP is >= 0.7)
        {
            if (narrJson.ValueKind == JsonValueKind.Array)
            {
                foreach (var e in narrJson.EnumerateArray())
                    narratives.Add(new(e.GetProperty("code").GetString()!, e.GetProperty("p").GetDouble()));
            }
            if (targetsJson.ValueKind == JsonValueKind.Array)
            {
                foreach (var e in targetsJson.EnumerateArray())
                {
                    var actorName = Actor.Get(e.GetProperty("actor").GetString()!)?.Name ?? e.GetProperty("name").GetString()!;
                    var tone = e.GetProperty("tone").GetString() switch
                    {
                        "neg" => Tone.Negative,
                        "pos" => Tone.Positive,
                        _ => Tone.Neutral,
                    };
                    targets.Add(new(actorName, tone));
                }
            }
        }

        narratives = narratives.OrderByDescending(n => n.Confidence).ToList();
        targets = targets.OrderBy(t => t.Tone == Tone.Negative ? 0 : t.Tone == Tone.Positive ? 1 : 2).ToList();

        return new PostAnalysis(
            text,
            Langs.GetValueOrDefault(lang, lang),
            techniques,
            narratives,
            targets,
            Explain(techniques, targets, narratives, fragments.Count + byCode.Values.Sum(l => l.Count)),
            modelVersion)
        {
            Fragments = fragments,
        };
    }

    public static PostAnalysis HeuristicFallback(string text)
    {
        var lower = text.ToLowerInvariant();
        var scores = Technique.All.Select(t =>
        {
            var spans = HeuristicCues[t.Code]
                .SelectMany(c => Regex.Matches(lower, Regex.Escape(c))
                    .Select(m => new TextSpan(m.Index, WordEnd(lower, m.Index + m.Length) - m.Index)))
                .ToList();
            var p = Math.Min(0.95, 0.06 + 0.29 * spans.Count + 0.01 * (t.Code.Length % 5));
            return new TechniqueScore(t.Code, p, p >= 0.35, spans);
        }).ToList();

        bool Has(string code) => scores.First(s => s.Code == code).Detected;
        var negative = Has("loaded_language") || Has("appeal_to_fear") || Has("fud");

        var targets = HeuristicActors
            .Where(a => a.Cues.Any(lower.Contains))
            .Select(a => new TargetMention(a.Actor, negative ? Tone.Negative : Tone.Neutral))
            .ToList();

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

        var lang = lower.Count(c => "ыэъё".Contains(c)) > lower.Count(c => "іїєґ".Contains(c)) ? "ru" : "uk";
        return new PostAnalysis(text, lang, scores, narratives, targets, explanation, HeuristicVersion);
    }

    private static int WordEnd(string s, int i)
    {
        while (i < s.Length && char.IsLetter(s[i])) i++;
        return i;
    }

    private static string Explain(List<TechniqueScore> t, List<TargetMention> targets, List<NarrativeHit> narr, int fragments)
    {
        var det = t.Where(x => x.Detected).OrderByDescending(x => x.Probability).ToList();
        if (det.Count == 0 && targets.Count == 0)
            return "Моделі не виявили технік маніпуляції в цьому тексті.";
        var parts = new List<string>();
        if (det.Count > 0)
            parts.Add($"Виявлено {det.Count} {Plural(det.Count, "техніку", "техніки", "технік")}: " +
                      string.Join(", ", det.Take(3).Select(x => $"{Technique.Get(x.Code).Name.ToLowerInvariant()} ({x.Probability:P0})")) + ".");
        if (fragments > 0)
            parts.Add($"Модель підсвітки позначила {fragments} {Plural(fragments, "фрагмент", "фрагменти", "фрагментів")}.");
        var neg = targets.Where(x => x.Tone == Tone.Negative).Select(x => x.Actor).ToList();
        var pos = targets.Where(x => x.Tone == Tone.Positive).Select(x => x.Actor).ToList();
        if (neg.Count > 0) parts.Add($"Негатив спрямовано на: {string.Join(", ", neg)}.");
        if (pos.Count > 0) parts.Add($"Позитивно подано: {string.Join(", ", pos)}.");
        if (narr.Count > 0) parts.Add($"Текст відповідає наративу «{Narrative.Get(narr[0].Code).Title}».");
        return string.Join(" ", parts);
    }

    private static string Plural(int n, string one, string few, string many) =>
        (n % 10 == 1 && n % 100 != 11) ? one : (n % 10 is >= 2 and <= 4 && n % 100 is < 12 or > 14) ? few : many;
}
