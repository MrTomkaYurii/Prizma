using FluentValidation;
using Mediator;
using Prizma.Application.Abstractions;

namespace Prizma.Application.Sources;

/// <summary>Результат багатовимірного порівняння 2–4 джерел за SQI, шириною довірчого інтервалу та мовною структурою.</summary>
public sealed record SourceComparisonDto(
    IReadOnlyList<SourceProfileDto> Sources,
    SourceProfileDto HighestSqiSource,
    SourceProfileDto LowestSqiSource,
    double SqiSpread);

/// <summary>Запит на порівняння обраного набору каналів (2..4 джерела).</summary>
public sealed record CompareSourcesQuery(IReadOnlyList<string> Handles) : IQuery<SourceComparisonDto>;

public sealed class CompareSourcesQueryValidator : AbstractValidator<CompareSourcesQuery>
{
    public CompareSourcesQueryValidator()
    {
        RuleFor(x => x.Handles)
            .NotNull().WithMessage("Список джерел для порівняння не може бути порожнім.")
            .Must(h => h.Where(s => !string.IsNullOrWhiteSpace(s)).Select(s => s.Trim().ToLowerInvariant()).Distinct().Count() is >= 2 and <= 4)
            .WithMessage("Для порівняння необхідно обрати від 2 до 4 різних джерел.");
    }
}

public sealed class CompareSourcesQueryHandler(ICorpusRepository repository)
    : IQueryHandler<CompareSourcesQuery, SourceComparisonDto>
{
    public async ValueTask<SourceComparisonDto> Handle(
        CompareSourcesQuery query,
        CancellationToken cancellationToken)
    {
        var all = await repository.GetSourcesAsync(cancellationToken);
        var requested = query.Handles
            .Where(h => !string.IsNullOrWhiteSpace(h))
            .Select(h => h.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var matched = requested
            .Select(h => all.FirstOrDefault(s => s.Source.Handle.Equals(h, StringComparison.OrdinalIgnoreCase)))
            .Where(s => s is not null)
            .Cast<SourceProfileDto>()
            .ToList();

        if (matched.Count < 2)
            throw new ValidationException("У корпусі знайдено менше ніж 2 із запитаних джерел для порівняння.");

        var best = matched.OrderByDescending(s => s.Sqi.Value).First();
        var worst = matched.OrderBy(s => s.Sqi.Value).First();

        return new SourceComparisonDto(
            matched,
            best,
            worst,
            Math.Round(best.Sqi.Value - worst.Sqi.Value, 4));
    }
}
