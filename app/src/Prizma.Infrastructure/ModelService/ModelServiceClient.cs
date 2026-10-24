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
/// <summary>Машинний переклад: тексти й відповідність речень оригіналу та перекладу.</summary>
public sealed record TranslationResult(string[] Texts, IReadOnlyList<IReadOnlyList<int[]>> Segments);

/// <summary>Пост у живому моніторі: id «канал/номер», канал, дата, перший рядок; після моделей — техніки й час запису.</summary>
public sealed record LiveFeedItem(string Id, string Channel, string? Date, string Title, string? At, List<string>? Detected, double? K1);

public sealed record LiveFeedResult(string Id, List<string> Detected, double K1);

/// <summary>Пачка постів на GPU: етап (wait_gpu / techniques / spans / political / spectrum / saving) і коли він почався.</summary>
public sealed record LiveFeedBatch(List<LiveFeedItem> Items, string Stage, string Started, string StageAt, int Done, int Of,
    List<LiveFeedResult>? Results);

public sealed record LiveFeed(string Now, int QueueTotal, int QueueN, List<LiveFeedItem> Queue, LiveFeedBatch? Batch,
    List<LiveFeedItem> Arrived, List<LiveFeedItem> Saved, string? LastCollect, string? NextFast,
    [property: System.Text.Json.Serialization.JsonPropertyName("arrived_24h")] int Arrived24h = 0,
    [property: System.Text.Json.Serialization.JsonPropertyName("saved_24h")] int Saved24h = 0);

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

    /// <summary>
    /// Машинний переклад для читання (NLLB-200 у сервісі, з кешем речень); null — сервіс недоступний.
    /// Segments[i] — відповідність речень i-го тексту: [оригінал_від, до, переклад_від, до].
    /// </summary>
    public async Task<TranslationResult?> TranslateAsync(IReadOnlyList<string> texts, string tgt = "en", CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("translate", new { texts, tgt }, ct);
            if (!resp.IsSuccessStatusCode) return null;
            var j = await resp.Content.ReadFromJsonAsync<JsonElement>(ct);
            var outTexts = j.GetProperty("texts").EnumerateArray().Select(x => x.GetString() ?? "").ToArray();
            var segs = j.TryGetProperty("segments", out var s) && s.ValueKind == JsonValueKind.Array
                ? s.EnumerateArray().Select(t => (IReadOnlyList<int[]>)t.EnumerateArray()
                    .Select(x => x.EnumerateArray().Select(v => v.GetInt32()).ToArray()).ToList()).ToList()
                : [];
            return new(outTexts, segs);
        }
        catch (Exception e) when (e is HttpRequestException or JsonException or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return null;
        }
    }

    /// <summary>
    /// Підсвітка за техніками на вимогу (POST /localize): для кожної знайденої техніки — речення [від, до, ймовірність],
    /// де вона явно виражена; порожній список — «у тексті загалом». null — сервіс недоступний.
    /// </summary>
    public async Task<Dictionary<string, List<double[]>>?> LocalizeAsync(string text, IEnumerable<string> detected, string kind = "post",
        CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("localize", new { text, detected = detected.ToList(), kind }, ct);
            if (!resp.IsSuccessStatusCode) return null;
            var j = await resp.Content.ReadFromJsonAsync<JsonElement>(ct);
            return j.GetProperty("techniques").EnumerateObject().ToDictionary(p => p.Name,
                p => p.Value.EnumerateArray().Select(x => x.EnumerateArray().Select(v => v.GetDouble()).ToArray()).ToList());
        }
        catch (Exception e) when (e is HttpRequestException or JsonException or InvalidOperationException
                                   or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return null;
        }
    }

    /// <summary>Пульт суперадміна: стан сервісу одним запитом (GET /admin/state) — монітори, перемикачі, кеші, база, журнал.</summary>
    public async Task<JsonElement?> AdminStateAsync(CancellationToken ct = default)
    {
        try { return await http.GetFromJsonAsync<JsonElement>("admin/state", ct); }
        catch (Exception e) when (e is HttpRequestException or JsonException or TaskCanceledException && !ct.IsCancellationRequested) { return null; }
    }

    /// <summary>Перемикач пульта (POST /admin/control): key — live_paused, collect, chunk, web_paused, spans, political, localize, mt_stream.</summary>
    public async Task<string?> AdminControlAsync(string key, object? value, CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("admin/control", new { key, value }, ct);
            return resp.IsSuccessStatusCode ? null : (await resp.Content.ReadAsStringAsync(ct));
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException && !ct.IsCancellationRequested) { return "Сервіс моделей недоступний."; }
    }

    /// <summary>Дія пульта (POST /admin/action): live_now, slow_now, web_now, clear_localize.</summary>
    public async Task<bool> AdminActionAsync(string action, CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("admin/action", new { action }, ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException && !ct.IsCancellationRequested) { return false; }
    }

    /// <summary>Розмір пачки живого конвеєра (null — авто); false в Ok — сервіс недоступний.</summary>
    public async Task<(bool Ok, int? Chunk)> LiveChunkAsync(CancellationToken ct = default)
    {
        try
        {
            var j = await http.GetFromJsonAsync<JsonElement>("live/config", ct);
            return (true, j.TryGetProperty("chunk", out var c) && c.ValueKind == JsonValueKind.Number ? c.GetInt32() : null);
        }
        catch (Exception e) when (e is HttpRequestException or JsonException or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return (false, null);
        }
    }

    /// <summary>Встановити розмір пачки (1, 2, 4, 8, 16, 32, 64 або null — авто). true — сервіс прийняв.</summary>
    public async Task<bool> SetLiveChunkAsync(int? chunk, CancellationToken ct = default)
    {
        try
        {
            using var resp = await http.PostAsJsonAsync("live/config", new { chunk }, ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException && !ct.IsCancellationRequested)
        {
            return false;
        }
    }

    /// <summary>Реальний процес живого конвеєра (GET /live/feed): черга, пачка на GPU з етапом, що надійшло й збережено.</summary>
    public async Task<LiveFeed?> LiveFeedAsync(CancellationToken ct = default)
    {
        try
        {
            return await http.GetFromJsonAsync<LiveFeed>("live/feed", Json, ct);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or NotSupportedException)
        {
            return null;
        }
    }

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
    };

    public async Task<bool> IsUpAsync(CancellationToken ct = default)
    {
        try { return (await http.GetAsync("health", ct)).IsSuccessStatusCode; }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { return false; }
    }
}
