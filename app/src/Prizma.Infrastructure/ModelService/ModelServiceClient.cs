using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Prizma.Infrastructure.ModelService;

/// <summary>Відповідь сервісу моделей (src/prizma/service/app.py, POST /analyze).</summary>
public sealed record AnalyzeResult(
    [property: JsonPropertyName("lang")] string Lang,
    [property: JsonPropertyName("techniques")] Dictionary<string, double> Techniques,
    [property: JsonPropertyName("detected")] List<string> Detected,
    [property: JsonPropertyName("spans")] JsonElement Spans,
    [property: JsonPropertyName("relevant_p")] double RelevantP,
    [property: JsonPropertyName("narratives")] JsonElement Narratives,
    [property: JsonPropertyName("targets")] JsonElement Targets,
    [property: JsonPropertyName("models")] Dictionary<string, string> Models);

/// <summary>Клієнт Python-сервісу моделей. Якщо сервіс не запущено — повертає null (інтерфейс показує це явно).</summary>
public sealed class ModelServiceClient(HttpClient http)
{
    public async Task<AnalyzeResult?> AnalyzeAsync(string text, CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("analyze", new { text }, ct);
            return resp.IsSuccessStatusCode ? await resp.Content.ReadFromJsonAsync<AnalyzeResult>(ct) : null;
        }
        catch (HttpRequestException) { return null; }
        catch (TaskCanceledException) when (!ct.IsCancellationRequested) { return null; }
    }

    public async Task<bool> IsUpAsync(CancellationToken ct = default)
    {
        try { return (await http.GetAsync("health", ct)).IsSuccessStatusCode; }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { return false; }
    }
}
