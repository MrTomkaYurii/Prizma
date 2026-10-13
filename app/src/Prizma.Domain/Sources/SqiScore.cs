namespace Prizma.Domain.Sources;

/// <summary>
/// Індекс якості джерела (SQI) з довірчим інтервалом: 0 — ненадійне, 1 — надійне (розділ 2.1 диплома).
/// Невизначеність завжди йде разом з оцінкою — це принцип застосунку.
/// </summary>
public readonly record struct SqiScore
{
    public double Value { get; }
    public double CiLow { get; }
    public double CiHigh { get; }

    public SqiScore(double value, double ciLow, double ciHigh)
    {
        if (value is < 0 or > 1) throw new ArgumentOutOfRangeException(nameof(value), "SQI має бути в межах 0…1.");
        if (ciLow > value || ciHigh < value) throw new ArgumentException("Інтервал має містити саму оцінку.");
        (Value, CiLow, CiHigh) = (value, Math.Max(0, ciLow), Math.Min(1, ciHigh));
    }

    public double Width => CiHigh - CiLow;
}

/// <summary>Підсумок джерела в рейтингу.</summary>
/// <param name="EnoughData">Чи достатньо даних для участі в рейтингу (інакше — позначка «замало даних»).</param>
public sealed record SourceRating(Source Source, SqiScore Sqi, int PostCount, double ShareRu, bool EnoughData);

public sealed record SqiPoint(DateOnly Date, SqiScore Sqi);
