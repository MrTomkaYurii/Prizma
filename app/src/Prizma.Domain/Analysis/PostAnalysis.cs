namespace Prizma.Domain.Analysis;

/// <summary>Фрагмент тексту, на який спирається рішення моделі (для підсвітки).</summary>
public readonly record struct TextSpan(int Start, int Length)
{
    public int End => Start + Length;
}

/// <summary>Відкалібрована (Платт) імовірність техніки і чи перевищено поріг рішення для цієї техніки.</summary>
public sealed record TechniqueScore(string Code, double Probability, bool Detected, IReadOnlyList<TextSpan> Evidence);

public sealed record NarrativeHit(string Code, double Confidence);

public enum Tone { Negative, Neutral, Positive }

/// <summary>На кого спрямовано текст і в якому тоні (шар «мішень» картки поста).</summary>
public sealed record TargetMention(string Actor, Tone Tone);

public enum RiskLevel { Low, Medium, High }

/// <summary>
/// Картка поста — чотири шари: техніки (як), мішень (проти кого), наративи (яку ідею),
/// пояснення (до чого підводить). Не вердикт «правда/неправда», а спостережувані ознаки.
/// </summary>
public sealed record PostAnalysis(
    string Text,
    string Language,
    IReadOnlyList<TechniqueScore> Techniques,
    IReadOnlyList<NarrativeHit> Narratives,
    IReadOnlyList<TargetMention> Targets,
    string? Explanation,
    string ModelVersion)
{
    /// <summary>
    /// Маніпулятивні фрагменти від окремої моделі підсвітки (span-модель): вона знаходить фрази, але не називає техніку.
    /// </summary>
    public IReadOnlyList<TextSpan> Fragments { get; init; } = [];

    public IEnumerable<TechniqueScore> Detected =>
        Techniques.Where(t => t.Detected).OrderByDescending(t => t.Probability);

    /// <summary>
    /// Рівень ризику для інтерфейсу: немає технік — низький; 1–2 — середній; 3+ або є наратив — високий.
    /// Тимчасове правило; згодом — поріг, відкалібрований на даних.
    /// </summary>
    public RiskLevel Risk
    {
        get
        {
            var detected = Detected.ToList();
            if (detected.Count == 0) return RiskLevel.Low;
            return detected.Count >= 3 || Narratives.Count > 0 ? RiskLevel.High : RiskLevel.Medium;
        }
    }
}
