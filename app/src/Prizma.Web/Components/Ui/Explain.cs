using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;
using Prizma.Web.Demo;

namespace Prizma.Web.Components.Ui;

/// <summary>
/// Коротке пояснення до поста мовою інтерфейсу — шаблон зі структурованих виходів моделей (як і українське, не LLM).
/// Українське пояснення будує конвеєр (RealData / PostAnalysisMapper); для англійської збираємо тут з тих самих даних.
/// </summary>
public static class Explain
{
    public static string? For(PostAnalysis a, UiLang L)
    {
        if (!L.En) return a.Explanation;
        var det = a.Detected.ToList();
        if (det.Count == 0 && a.Targets.Count == 0 && a.Narratives.Count == 0)
            return L["Моделі не виявили технік маніпуляції в цьому тексті."];
        var parts = new List<string>();
        if (det.Count > 0)
            parts.Add($"{det.Count} {(det.Count == 1 ? "technique" : "techniques")} detected: " +
                      string.Join(", ", det.Take(3).Select(x => $"{L[Technique.Get(x.Code).Name].ToLowerInvariant()} ({x.Probability:P0})")) + ".");
        if (a.Fragments.Count > 0)
            parts.Add($"The highlighting model marked {a.Fragments.Count} {(a.Fragments.Count == 1 ? "fragment" : "fragments")}.");
        var neg = a.Targets.Where(x => x.Tone == Tone.Negative).Select(x => L[x.Actor]).ToList();
        var pos = a.Targets.Where(x => x.Tone == Tone.Positive).Select(x => L[x.Actor]).ToList();
        if (neg.Count > 0) parts.Add($"Negativity is aimed at: {string.Join(", ", neg)}.");
        if (pos.Count > 0) parts.Add($"Presented positively: {string.Join(", ", pos)}.");
        if (a.Narratives.Count > 0) parts.Add($"The text matches the narrative “{L[Narrative.Get(a.Narratives[0].Code).Title]}”.");
        return parts.Count == 0 ? L["Моделі не виявили технік маніпуляції в цьому тексті."] : string.Join(" ", parts);
    }
}
