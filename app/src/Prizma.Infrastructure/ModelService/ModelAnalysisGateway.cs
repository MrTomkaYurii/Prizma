using Prizma.Application.Abstractions;

namespace Prizma.Infrastructure.ModelService;

/// <summary>
/// Реалізація <see cref="ITextAnalysisGateway"/>: звертається до Python-сервісу моделей ПРИЗМИ (FastAPI),
/// а за його відсутності прозоро переходить на резервний локальний аналізатор із явною позначкою.
/// </summary>
public sealed class ModelAnalysisGateway(ModelServiceClient client) : ITextAnalysisGateway
{
    public async ValueTask<TextAnalysisOutcome> AnalyzeTextAsync(string text, CancellationToken ct = default)
    {
        var remote = await client.AnalyzeAsync(text, ct);
        if (remote is not null)
        {
            var version = $"{remote.Models.GetValueOrDefault("techniques", "gemma2-2b-lora")} · {remote.Models.GetValueOrDefault("targets", "xlmr-5fold")}";
            var analysis = PostAnalysisMapper.ToDomain(
                text,
                remote.Lang,
                remote.Techniques,
                remote.Detected,
                remote.Spans,
                remote.RelevantP,
                remote.Narratives,
                remote.Targets,
                version);
            return new TextAnalysisOutcome(analysis, FromTrainedModels: true);
        }

        var fallback = PostAnalysisMapper.HeuristicFallback(text);
        return new TextAnalysisOutcome(fallback, FromTrainedModels: false);
    }

    public async ValueTask<UrlAnalysisOutcome> AnalyzeUrlAsync(string url, CancellationToken ct = default)
    {
        var remote = await client.AnalyzeUrlAsync(url, ct);
        if (remote.Error is not null || remote.Result is not { } r || string.IsNullOrWhiteSpace(remote.Text))
        {
            return new UrlAnalysisOutcome(
                IsSuccess: false,
                Analysis: null,
                Source: null,
                ChunksCount: 0,
                ErrorMessage: remote.Error ?? "Не вдалося завантажити або проаналізувати матеріал за вказаним посиланням.");
        }

        var version = $"{r.Models.GetValueOrDefault("techniques", "gemma2-2b-lora")} · {r.Models.GetValueOrDefault("targets", "xlmr-5fold")}";
        var analysis = PostAnalysisMapper.ToDomain(
            remote.Text,
            r.Lang,
            r.Techniques,
            r.Detected,
            r.Spans,
            r.RelevantP,
            r.Narratives,
            r.Targets,
            version);

        var src = remote.Source is { } u
            ? new AnalyzedUrlSourceDto(u.Kind, u.Title, u.Channel, u.MsgId, u.Date, u.Site, u.InDb)
            : null;

        return new UrlAnalysisOutcome(
            IsSuccess: true,
            Analysis: analysis,
            Source: src,
            ChunksCount: remote.Chunks,
            ErrorMessage: null);
    }

    public async ValueTask<bool> IsModelServiceHealthyAsync(CancellationToken ct = default) =>
        await client.IsUpAsync(ct);
}
