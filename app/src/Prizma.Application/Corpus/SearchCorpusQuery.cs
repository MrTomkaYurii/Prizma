using FluentValidation;
using Mediator;
using Prizma.Application.Abstractions;
using Prizma.Domain.Catalog;

namespace Prizma.Application.Corpus;

/// <summary>Комплексна відповідь повнотекстового пошуку по джерелах, темах, каталогу технік, наративах і новинах.</summary>
public sealed record CorpusSearchResultDto(
    string Query,
    IReadOnlyList<SourceProfileDto> Sources,
    IReadOnlyList<TopicSummaryDto> Topics,
    IReadOnlyList<Technique> Techniques,
    IReadOnlyList<Narrative> Narratives,
    IReadOnlyList<NewsPostDto> News)
{
    public int TotalHits => Sources.Count + Topics.Count + Techniques.Count + Narratives.Count + News.Count;
}

/// <summary>Запит на наскрізний пошук по корпусу ПРИЗМИ.</summary>
public sealed record SearchCorpusQuery(string Query, int MaxNews = 50) : IQuery<CorpusSearchResultDto>;

public sealed class SearchCorpusQueryValidator : AbstractValidator<SearchCorpusQuery>
{
    public SearchCorpusQueryValidator()
    {
        RuleFor(x => x.Query)
            .NotEmpty().WithMessage("Пошуковий запит не може бути порожнім.")
            .MaximumLength(200).WithMessage("Пошуковий запит занадто довгий (максимум 200 символів).");

        RuleFor(x => x.MaxNews)
            .InclusiveBetween(1, 200).WithMessage("Ліміт видачі новин має бути в діапазоні 1…200.");
    }
}

public sealed class SearchCorpusQueryHandler(ICorpusRepository repository)
    : IQueryHandler<SearchCorpusQuery, CorpusSearchResultDto>
{
    public async ValueTask<CorpusSearchResultDto> Handle(
        SearchCorpusQuery request,
        CancellationToken cancellationToken)
    {
        var q = request.Query.Trim();
        var sourcesTask = repository.GetSourcesAsync(cancellationToken);
        var topicsTask = repository.GetTopicsAsync(cancellationToken);
        var newsTask = repository.GetNewsAsync(maxCount: 2000, ct: cancellationToken);

        var sources = (await sourcesTask)
            .Where(s => Has(s.Source.Title, q) || Has(s.Source.Handle, q))
            .ToList();

        var topics = (await topicsTask)
            .Where(t => Has(t.Title, q) || t.Keywords.Any(k => Has(k, q)))
            .ToList();

        var techniques = Technique.All
            .Where(t => Has(t.Name, q) || Has(t.Description, q) || t.Code.Equals(q, StringComparison.OrdinalIgnoreCase))
            .ToList();

        var narratives = Narrative.All
            .Where(n => Has(n.Title, q) || n.Code.Equals(q, StringComparison.OrdinalIgnoreCase))
            .ToList();

        var news = (await newsTask)
            .Where(n => Has(n.Analysis.Text, q))
            .Take(request.MaxNews)
            .ToList();

        return new CorpusSearchResultDto(q, sources, topics, techniques, narratives, news);
    }

    private static bool Has(string text, string query) =>
        text.Contains(query, StringComparison.OrdinalIgnoreCase);
}
