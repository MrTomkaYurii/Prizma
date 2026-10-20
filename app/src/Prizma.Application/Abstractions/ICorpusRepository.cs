using Prizma.Domain.Analysis;
using Prizma.Domain.Sources;

namespace Prizma.Application.Abstractions;

/// <summary>Профіль джерела у шарі сценаріїв (SQI базова та SQI-E за експозицією, частка технік, кількість постів).</summary>
public sealed record SourceProfileDto(
    Source Source,
    SqiScore Sqi,
    SqiScore SqiExposure,
    int PostCount,
    int WindowPostCount,
    double ShareRu,
    double? AsymmetryK3,
    double? SharePolitical,
    bool EnoughData);

/// <summary>Подія / інформаційний сюжет, виділений кластеризацією корпусу.</summary>
public sealed record TopicSummaryDto(
    string Id,
    string Title,
    IReadOnlyList<string> Keywords,
    DateTime StartKyiv,
    DateTime EndKyiv,
    int PostCount,
    int SourceCount);

/// <summary>Проаналізований пост із корпусу з метаданими каналу, сюжетом та карткою PostAnalysis.</summary>
public sealed record NewsPostDto(
    string Id,
    Source Source,
    DateTime PublishedAtKyiv,
    int Views,
    string? TopicId,
    PostAnalysis Analysis);

/// <summary>Зведені показники корпусу для оглядових панелей.</summary>
public sealed record CorpusOverviewDto(
    int TotalSources,
    int TotalTopics,
    int TotalPosts,
    int HighRiskPosts,
    double MeanSqiImi,
    double MeanSqiUnlabeled,
    double MeanSqiOfficialList);

/// <summary>Репозиторій читання корпусу новин, сюжетів та рейтингів SQI (реалізується в Prizma.Infrastructure).</summary>
public interface ICorpusRepository
{
    ValueTask<IReadOnlyList<SourceProfileDto>> GetSourcesAsync(CancellationToken ct = default);
    ValueTask<SourceProfileDto?> GetSourceByHandleAsync(string handle, CancellationToken ct = default);
    ValueTask<IReadOnlyList<TopicSummaryDto>> GetTopicsAsync(CancellationToken ct = default);
    ValueTask<IReadOnlyList<NewsPostDto>> GetNewsAsync(DateTime? sinceKyiv = null, int maxCount = 500, CancellationToken ct = default);
    ValueTask<NewsPostDto?> GetNewsByIdAsync(string id, CancellationToken ct = default);
    ValueTask<CorpusOverviewDto> GetOverviewAsync(CancellationToken ct = default);
}
