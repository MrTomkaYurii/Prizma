using Prizma.Domain.Analysis;

namespace Prizma.Application.Abstractions;

/// <summary>Метадані джерела при аналізі за зовнішнім посиланням (Telegram-пост або веб-стаття).</summary>
public sealed record AnalyzedUrlSourceDto(
    string Kind,
    string Title,
    string? Channel,
    long? MessageId,
    string? PublishedDate,
    string? Site,
    bool ExistsInCorpus);

/// <summary>Результат аналізу тексту моделями ПРИЗМИ (або резервним евристичним аналізатором, якщо ML-сервіс вимкнено).</summary>
public sealed record TextAnalysisOutcome(
    PostAnalysis Analysis,
    bool FromTrainedModels);

/// <summary>Результат аналізу за посиланням (URL).</summary>
public sealed record UrlAnalysisOutcome(
    bool IsSuccess,
    PostAnalysis? Analysis,
    AnalyzedUrlSourceDto? Source,
    int ChunksCount,
    string? ErrorMessage);

/// <summary>Шлюз до сервісу моделей ПРИЗМИ (FastAPI Python + резервний локальний аналізатор).</summary>
public interface ITextAnalysisGateway
{
    ValueTask<TextAnalysisOutcome> AnalyzeTextAsync(string text, CancellationToken ct = default);
    ValueTask<UrlAnalysisOutcome> AnalyzeUrlAsync(string url, CancellationToken ct = default);
    ValueTask<bool> IsModelServiceHealthyAsync(CancellationToken ct = default);
}
