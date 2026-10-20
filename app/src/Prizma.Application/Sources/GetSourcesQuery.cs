using Mediator;
using Prizma.Application.Abstractions;
using Prizma.Domain.Sources;

namespace Prizma.Application.Sources;

/// <summary>Запит на отримання рейтингу джерел із фільтрацією за групою еталону та сортуванням за SQI / обсягом вибірки.</summary>
public sealed record GetSourcesQuery(
    SourceGroup? Group = null,
    bool OnlyEnoughData = false,
    string SortBy = "sqi_desc") : IQuery<IReadOnlyList<SourceProfileDto>>;

public sealed class GetSourcesQueryHandler(ICorpusRepository repository)
    : IQueryHandler<GetSourcesQuery, IReadOnlyList<SourceProfileDto>>
{
    public async ValueTask<IReadOnlyList<SourceProfileDto>> Handle(
        GetSourcesQuery query,
        CancellationToken cancellationToken)
    {
        var all = await repository.GetSourcesAsync(cancellationToken);
        IEnumerable<SourceProfileDto> filtered = all;

        if (query.Group is { } g)
            filtered = filtered.Where(s => s.Source.Group == g);

        if (query.OnlyEnoughData)
            filtered = filtered.Where(s => s.EnoughData);

        filtered = query.SortBy switch
        {
            "sqi_asc" => filtered.OrderBy(s => s.Sqi.Value),
            "sqi_e_desc" => filtered.OrderByDescending(s => s.SqiExposure.Value),
            "posts_desc" => filtered.OrderByDescending(s => s.PostCount),
            _ => filtered.OrderByDescending(s => s.Sqi.Value),
        };

        return filtered.ToList();
    }
}
