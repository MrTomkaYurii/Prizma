using System.Text.Json;
using System.Text.RegularExpressions;
using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;
using Prizma.Domain.Sources;
using Prizma.Infrastructure.AppDb;

namespace Prizma.Web.Demo;

/// <summary>
/// Переводить базу застосунку (research/08_app/export_app_db.py) у моделі сторінок. Усі оцінки — від власних моделей:
/// техніки (Gemma 2-2B + LoRA з перекладами, Платт, пороги за OOF), фрагменти (span-модель), мішень/тон/наративи
/// (XLM-R, ансамбль 5 фолдів), SQI-E джерел. Пояснення — шаблон зі структурованих виходів, без LLM.
/// </summary>
internal static class RealData
{
    /// <summary>Тека зібраних фото (PRIZMA_HOME/data/telegram/media); роздається застосунком за адресою /media.</summary>
    public static string? MediaRoot { get; set; }

    public static DraftPhoto? Photo(string? firstDate, string? channel, long? msg) =>
        firstDate is { } d && DateOnly.TryParse(d, out var first)
            ? new("Це фото вже публікувалося раніше", first, $"@{channel}, пост {msg}, {first:dd.MM.yyyy}")
            : null;

    /// <summary>Адреса фото за id новини в застосунку («канал.номер»).</summary>
    public static string? PhotoUrlOf(string newsId)
    {
        var i = newsId.LastIndexOf('.');
        return i > 0 && long.TryParse(newsId[(i + 1)..], out var m) ? PhotoUrl(newsId[..i], m) : null;
    }

    private static string? PhotoUrl(string channel, long msgId) =>
        MediaRoot is { } root && File.Exists(Path.Combine(root, channel, $"{msgId}.jpg")) ? $"media/{channel}/{msgId}.jpg" : null;

    private static readonly Dictionary<string, string> Langs = new() { ["uk"] = "uk", ["ru"] = "ru" };

    public static void Load(DraftData target, AppDbReader db)
    {
        var meta = db.Meta().ToDictionary(kv => kv.Key, kv => kv.Value.Trim('"'));
        var model = ModelTag(meta);

        var srcRows = db.Sources();
        var stats = srcRows.ToDictionary(r => r.Channel, r => new SourceStats(r.Sqi, r.ShareRu, r.SharePolitical, r.K3));
        var sources = srcRows.Select(r =>
        {
            var group = r.Group switch { "imi_white" => SourceGroup.ImiWhite, "official_list" => SourceGroup.OfficialList, _ => SourceGroup.Unlabeled };
            if (r.Kind == "web" && r.SqiE is null && r.Sqi is null)
                return new DraftSource(new Source(r.Channel, r.Title, SourceKind.Website, group), new SqiScore(0.5, 0, 1),
                    $"{r.Posts:N0} статей зібрано · SQI сайту ще не обчислено") { Rated = false, Url = r.Url };
            var v = (r.SqiE ?? r.Sqi ?? 50) / 100.0;
            var sqi = new SqiScore(Math.Clamp(v, 0, 1), Math.Min(v, (r.SqiELo ?? r.SqiLo ?? v * 100) / 100.0),
                Math.Max(v, (r.SqiEHi ?? r.SqiHi ?? v * 100) / 100.0));
            if (r.Kind == "web")
            {
                var few = r.Notes?.Contains("мало свіжих") == true;
                var wp = new List<string> { $"{r.Posts:N0} статей зібрано", "SQI за абзацами статей" };
                if (r.ShareRu is { } wru) wp.Add($"рос. мовою {wru:P0}");
                if (r.Sqi is { } wraw) wp.Add($"сирий SQI {wraw:0.0}");
                if (few) wp.Add("замало свіжих статей");
                return new DraftSource(new Source(r.Channel, r.Title, SourceKind.Website, group), sqi, string.Join(" · ", wp))
                    { Url = r.Url, SiteBand = few ? "few" : null };
            }
            var parts = new List<string> { $"{r.WindowPosts:N0} постів за 30 днів" };
            if (r.ShareRu is { } ru) parts.Add($"рос. мовою {ru:P0}");
            if (r.SharePolitical is { } sp) parts.Add($"політичних {sp:P0}");
            if (r.Sqi is { } raw) parts.Add($"сирий SQI {raw:0.0}");
            return new DraftSource(new Source(r.Channel, r.Title, SourceKind.TelegramChannel, group), sqi, string.Join(" · ", parts));
        }).OrderByDescending(s => s.Rated).ThenByDescending(s => s.Sqi.Value).ToList();
        // словесна оцінка сайтів — третини серед сайтів з достатніми даними (шкала сайтів інша, ніж каналів)
        var ranked = sources.Where(s => s.Source.Kind == SourceKind.Website && s.Rated && s.SiteBand is null)
            .OrderByDescending(s => s.Sqi.Value).ToList();
        for (var i = 0; i < ranked.Count; i++)
        {
            var band = i < ranked.Count / 3.0 ? "high" : i >= ranked.Count * 2 / 3.0 ? "low" : "mid";
            sources[sources.IndexOf(ranked[i])] = ranked[i] with { SiteBand = band };
        }

        var topics = Topics(db);

        var known = sources.Select(s => s.Source.Handle).ToHashSet();
        var rows = db.News();
        var all = rows.Where(n => known.Contains(n.Channel)).Select(n => ToNews(n, model)).OrderByDescending(n => n.Date).ToList();
        var news = all.Where(n => !n.IsArticle).ToList();
        var articles = all.Where(n => n.IsArticle).ToList();
        var now = all.Count > 0 ? all.Max(n => n.Date) : DateTime.Now;  // «зараз» — найсвіжіший пост чи стаття
        target.SetReal(sources, topics, news, now, model, meta, stats, rows.Count == 0 ? 0 : rows.Max(r => r.RowId));

        target.SetWebAndFactcheck(articles, [], []);
        LoadFactcheck(target, db);
        target.SetDiffusion(DiffusionCorpus.Load(db, meta));
    }

    /// <summary>Спростування й збіги (перечитуються й тоді, коли живий цикл сайтів дописав нові).</summary>
    public static void LoadFactcheck(DraftData target, AppDbReader db)
    {
        var refs = db.Refutations().Select(r => new DraftRefutation(r.Id.Replace('/', '.'), r.Factchecker, r.Date, r.Title, r.Claim, r.Verdict, r.Url))
            .OrderByDescending(r => r.Date).ToList();
        var byId = refs.ToDictionary(r => r.Id);
        var matches = db.ClaimMatches().Where(m => byId.ContainsKey(m.RefId.Replace('/', '.')))
            .Select(m => new DraftClaimMatch(byId[m.RefId.Replace('/', '.')], m.NewsId.Replace('/', '.'), m.Score, m.Overlap, m.After, m.Stance)).ToList();
        target.SetFactcheck(refs, matches);
    }

    public static List<DraftTopic> Topics(AppDbReader db) => db.Topics().Select(t => new DraftTopic(t.Id, t.Title,
        t.Keywords.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).Take(5).ToArray())).DistinctBy(t => t.Id).ToList();

    /// <summary>Модель-тег для показу (живий конвеєр і пакетний експорт використовують ті самі моделі).</summary>
    public static string ModelTag(IReadOnlyDictionary<string, string> meta) =>
        $"{meta.GetValueOrDefault("technique_model")} · {meta.GetValueOrDefault("target_model")}";

    public static DraftNews ToNews(NewsRow r, string model)
    {
        var analysis = ToAnalysis(r.Text, r.Lang, JsonSerializer.Deserialize<Dictionary<string, double>>(r.TechniquesJson) ?? [],
            r.Detected.Split(',', StringSplitOptions.RemoveEmptyEntries), JsonDocument.Parse(r.SpansJson).RootElement,
            r.RelevantP, JsonDocument.Parse(r.NarrativesJson).RootElement, JsonDocument.Parse(r.TargetsJson).RootElement, model);
        var photo = Photo(r.PhotoFirstDate, r.PhotoFirstChannel, r.PhotoFirstMsg);
        var article = r.Kind == "web";
        return new DraftNews(r.Id.Replace('/', '.'), r.Channel, r.TopicId ?? "", r.Date,
            article && !string.IsNullOrWhiteSpace(r.ArticleTitle) ? r.ArticleTitle! : Title(r.Text), r.Text, r.Views, analysis, photo)
        {
            // політичний шар для статей ще не перевірено (модель вважає політичними ≈ 96 % абзаців) — не показуємо
            Political = !article && r.RelevantP is >= 0.7,
            IngestedAt = r.IngestedAt,
            PhotoUrl = article ? null : PhotoUrl(r.Channel, r.MsgId),
            IsArticle = article,
            Url = r.Url,
        };
    }

    /// <summary>Результати моделей → картка поста (спільне для бази застосунку й сервісу моделей).</summary>
    public static PostAnalysis ToAnalysis(string text, string lang, IReadOnlyDictionary<string, double> probs, IEnumerable<string> detectedCodes,
        JsonElement spans, double? relevantP, JsonElement narrJson, JsonElement targetsJson, string model)
    {
        var detected = detectedCodes.ToHashSet();
        // фрагмент: [початок, кінець] або [початок, кінець, техніка] — техніку приписує модель технік за реченням фрагмента
        var byCode = new Dictionary<string, List<TextSpan>>();
        var fragments = new List<TextSpan>();
        foreach (var sp in spans.EnumerateArray())
        {
            if (sp.GetArrayLength() < 2) continue;
            int a = sp[0].GetInt32(), b = sp[1].GetInt32();
            if (b <= a) continue;
            var code = sp.GetArrayLength() > 2 ? sp[2].GetString() : null;
            if (!string.IsNullOrEmpty(code) && detected.Contains(code))
                (byCode.TryGetValue(code, out var l) ? l : byCode[code] = []).Add(new TextSpan(a, b - a));
            else fragments.Add(new TextSpan(a, b - a));
        }
        var techniques = probs.Select(kv => new TechniqueScore(kv.Key, kv.Value, detected.Contains(kv.Key),
            byCode.GetValueOrDefault(kv.Key) ?? [])).ToList();

        var narratives = new List<NarrativeHit>();
        var targets = new List<TargetMention>();
        if (relevantP is >= 0.7)  // політичний шар — лише для політичних постів (поріг з калібрування)
        {
            foreach (var e in narrJson.EnumerateArray())
                narratives.Add(new(e.GetProperty("code").GetString()!, e.GetProperty("p").GetDouble()));
            foreach (var e in targetsJson.EnumerateArray())
                targets.Add(new(Actor.Get(e.GetProperty("actor").GetString()!)?.Name ?? e.GetProperty("name").GetString()!, e.GetProperty("tone").GetString() switch
                {
                    "neg" => Tone.Negative, "pos" => Tone.Positive, _ => Tone.Neutral,
                }));
        }
        narratives = narratives.OrderByDescending(n => n.Confidence).ToList();
        targets = targets.OrderBy(t => t.Tone == Tone.Negative ? 0 : t.Tone == Tone.Positive ? 1 : 2).ToList();
        return new PostAnalysis(text, Langs.GetValueOrDefault(lang, lang), techniques, narratives, targets,
            Explain(techniques, targets, narratives, fragments.Count + byCode.Values.Sum(l => l.Count)), model)
        {
            Fragments = fragments,
        };
    }

    /// <summary>Пояснення-шаблон зі структурованих виходів моделей (не LLM).</summary>
    private static string Explain(List<TechniqueScore> t, List<TargetMention> targets, List<NarrativeHit> narr, int fragments)
    {
        var det = t.Where(x => x.Detected).OrderByDescending(x => x.Probability).ToList();
        if (det.Count == 0 && targets.Count == 0)
            return "Моделі не виявили технік маніпуляції в цьому тексті.";
        var parts = new List<string>();
        if (det.Count > 0)
            parts.Add($"Виявлено {det.Count} {Plural(det.Count, "техніку", "техніки", "технік")}: " +
                      string.Join(", ", det.Take(3).Select(x => $"{Technique.Get(x.Code).Name.ToLowerInvariant()} ({x.Probability:P0})")) + ".");
        if (fragments > 0) parts.Add($"Модель підсвітки позначила {fragments} {Plural(fragments, "фрагмент", "фрагменти", "фрагментів")}.");
        var neg = targets.Where(x => x.Tone == Tone.Negative).Select(x => x.Actor).ToList();
        var pos = targets.Where(x => x.Tone == Tone.Positive).Select(x => x.Actor).ToList();
        if (neg.Count > 0) parts.Add($"Негатив спрямовано на: {string.Join(", ", neg)}.");
        if (pos.Count > 0) parts.Add($"Позитивно подано: {string.Join(", ", pos)}.");
        if (narr.Count > 0) parts.Add($"Текст відповідає наративу «{Narrative.Get(narr[0].Code).Title}».");
        // лише нейтральні згадки й без технік — теж явне пояснення, а не порожнє місце
        return parts.Count == 0 ? "Моделі не виявили технік маніпуляції в цьому тексті." : string.Join(" ", parts);
    }

    private static string Plural(int n, string one, string few, string many) =>
        (n % 10 == 1 && n % 100 != 11) ? one : (n % 10 is >= 2 and <= 4 && n % 100 is < 12 or > 14) ? few : many;

    private static string Title(string text)
    {
        var line = text.Trim().Split('\n')[0];
        line = Regex.Replace(line, @"^[^\p{L}\p{N}«""]+", "").Trim();
        var m = Regex.Match(line, @"^(.{25,}?[.!?])(\s|$)");
        var s = m.Success ? m.Groups[1].Value : line;
        return s.Length <= 140 ? s : s[..140].TrimEnd() + "…";
    }
}
