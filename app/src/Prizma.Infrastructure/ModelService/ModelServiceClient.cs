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

/// <summary>Звідки взято текст для аналізу за посиланням.</summary>
public sealed record UrlSource(
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("channel")] string? Channel,
    [property: JsonPropertyName("msg_id")] long? MsgId,
    [property: JsonPropertyName("date")] string? Date,
    [property: JsonPropertyName("site")] string? Site,
    [property: JsonPropertyName("in_db")] bool InDb);

/// <summary>Аналіз за посиланням: текст, звідки він, на скільки частин поділено, і результат моделей (або помилка).</summary>
public sealed record UrlAnalysis(string? Text, UrlSource? Source, int Chunks, AnalyzeResult? Result, string? Error);

/// <summary>Стан живого конвеєра (час — UTC).</summary>
public sealed record LiveStatus(DateTime? LastCollect, DateTime? NextPoll, DateTime? LastNewAt, bool CollectOk);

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

    public async Task<UrlAnalysis> AnalyzeUrlAsync(string url, CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("analyze_url", new { url }, ct);
            var body = await resp.Content.ReadFromJsonAsync<JsonElement>(ct);
            if (!resp.IsSuccessStatusCode)
                return new(null, null, 0, null, body.TryGetProperty("detail", out var d) ? d.ToString() : $"Помилка сервісу ({(int)resp.StatusCode})");
            return new(body.GetProperty("text").GetString(), body.GetProperty("source").Deserialize<UrlSource>(),
                body.GetProperty("chunks").GetInt32(), body.Deserialize<AnalyzeResult>(), null);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return new(null, null, 0, null, "Сервіс моделей не запущено — аналіз за посиланням недоступний.");
        }
    }

    /// <summary>Стан живого конвеєра: коли востаннє збирали, коли наступна перевірка каналів, коли надійшов новий пост.</summary>
    public async Task<LiveStatus?> StatusAsync(CancellationToken ct = default)
    {
        try
        {
            var j = await http.GetFromJsonAsync<JsonElement>("status", ct);
            if (!j.TryGetProperty("live", out var l) || l.ValueKind != JsonValueKind.Object) return null;
            DateTime? T(string k) => l.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String
                && DateTimeOffset.TryParse(v.GetString(), out var d) ? d.UtcDateTime : null;
            return new(T("last_collect"), T("next_fast"), T("last_new_at"),
                l.TryGetProperty("collect_ok", out var ok) && ok.ValueKind == JsonValueKind.True);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException) { return null; }
    }

    public async Task<bool> IsUpAsync(CancellationToken ct = default)
    {
        try { return (await http.GetAsync("health", ct)).IsSuccessStatusCode; }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { return false; }
    }
}
