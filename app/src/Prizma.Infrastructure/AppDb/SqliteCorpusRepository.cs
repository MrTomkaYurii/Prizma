using System.Text.Json;
using Prizma.Application.Abstractions;
using Prizma.Domain.Analysis;
using Prizma.Domain.Sources;
using Prizma.Infrastructure.ModelService;

namespace Prizma.Infrastructure.AppDb;

/// <summary>
/// Реалізація <see cref="ICorpusRepository"/> поверх бази SQLite <see cref="AppDbReader"/>.
/// Якщо файл бази даних відсутній (наприклад, у тестовому середовищі чи CI), повертає базовий еталонний набір каналів.
/// </summary>
public sealed class SqliteCorpusRepository(AppDbReader db) : ICorpusRepository
{
    private readonly Lock _sync = new();
    private IReadOnlyList<SourceProfileDto>? _sourcesCache;
    private IReadOnlyList<TopicSummaryDto>? _topicsCache;
    private IReadOnlyList<NewsPostDto>? _newsCache;

    public ValueTask<IReadOnlyList<SourceProfileDto>> GetSourcesAsync(CancellationToken ct = default)
    {
        EnsureLoaded();
        return ValueTask.FromResult(_sourcesCache!);
    }

    public ValueTask<SourceProfileDto?> GetSourceByHandleAsync(string handle, CancellationToken ct = default)
    {
        EnsureLoaded();
        var match = _sourcesCache!.FirstOrDefault(s =>
            s.Source.Handle.Equals(handle.Trim(), StringComparison.OrdinalIgnoreCase));
        return ValueTask.FromResult(match);
    }

    public ValueTask<IReadOnlyList<TopicSummaryDto>> GetTopicsAsync(CancellationToken ct = default)
    {
        EnsureLoaded();
        return ValueTask.FromResult(_topicsCache!);
    }

    public ValueTask<IReadOnlyList<NewsPostDto>> GetNewsAsync(
        DateTime? sinceKyiv = null,
        int maxCount = 500,
        CancellationToken ct = default)
    {
        EnsureLoaded();
        IEnumerable<NewsPostDto> q = _newsCache!;
        if (sinceKyiv is { } s)
            q = q.Where(n => n.PublishedAtKyiv >= s);
        return ValueTask.FromResult<IReadOnlyList<NewsPostDto>>(q.Take(maxCount).ToList());
    }

    public ValueTask<NewsPostDto?> GetNewsByIdAsync(string id, CancellationToken ct = default)
    {
        EnsureLoaded();
        var match = _newsCache!.FirstOrDefault(n => n.Id.Equals(id, StringComparison.OrdinalIgnoreCase));
        return ValueTask.FromResult(match);
    }

    public ValueTask<CorpusOverviewDto> GetOverviewAsync(CancellationToken ct = default)
    {
        EnsureLoaded();
        var sources = _sourcesCache!;
        var topics = _topicsCache!;
        var news = _newsCache!;

        double MeanFor(SourceGroup g)
        {
            var groupSources = sources.Where(s => s.Source.Group == g).ToList();
            return groupSources.Count == 0 ? 0 : Math.Round(groupSources.Average(s => s.Sqi.Value), 4);
        }

        return ValueTask.FromResult(new CorpusOverviewDto(
            TotalSources: sources.Count,
            TotalTopics: topics.Count,
            TotalPosts: news.Count,
            HighRiskPosts: news.Count(n => n.Analysis.Risk == RiskLevel.High),
            MeanSqiImi: MeanFor(SourceGroup.ImiWhite),
            MeanSqiUnlabeled: MeanFor(SourceGroup.Unlabeled),
            MeanSqiOfficialList: MeanFor(SourceGroup.OfficialList)));
    }

    private void EnsureLoaded()
    {
        if (_sourcesCache is not null) return;
        lock (_sync)
        {
            if (_sourcesCache is not null) return;
            if (db.Exists)
            {
                LoadFromSqlite();
            }
            else
            {
                LoadFallbackSeed();
            }
        }
    }

    private void LoadFromSqlite()
    {
        var meta = db.Meta().ToDictionary(kv => kv.Key, kv => kv.Value.Trim('"'));
        var modelTag = $"{meta.GetValueOrDefault("technique_model", "gemma2-2b")} · {meta.GetValueOrDefault("target_model", "xlmr-5fold")}";

        var srcRows = db.Sources();
        var sources = srcRows.Select(r =>
        {
            var group = r.Group switch
            {
                "imi_white" => SourceGroup.ImiWhite,
                "official_list" => SourceGroup.OfficialList,
                _ => SourceGroup.Unlabeled,
            };

            var sqiBase = ToSqiScore(r.Sqi, r.SqiLo, r.SqiHi);
            var sqiExp = ToSqiScore(r.SqiE ?? r.Sqi, r.SqiELo ?? r.SqiLo, r.SqiEHi ?? r.SqiHi);

            return new SourceProfileDto(
                Source: new Source(r.Channel, r.Title, SourceKind.TelegramChannel, group),
                Sqi: sqiExp,
                SqiExposure: sqiBase,
                PostCount: r.Posts,
                WindowPostCount: r.WindowPosts,
                ShareRu: r.ShareRu ?? 0,
                AsymmetryK3: r.K3,
                SharePolitical: r.SharePolitical,
                EnoughData: r.WindowPosts >= 30);
        }).OrderByDescending(s => s.Sqi.Value).ToList();

        var sourceMap = sources.ToDictionary(s => s.Source.Handle, s => s.Source, StringComparer.OrdinalIgnoreCase);

        var topics = db.Topics()
            .Select(t => new TopicSummaryDto(
                t.Id,
                t.Title,
                t.Keywords.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).Take(6).ToArray(),
                t.Start,
                t.End,
                t.NPosts,
                t.NSources))
            .DistinctBy(t => t.Id)
            .ToList();

        var news = db.News()
            .Where(r => sourceMap.ContainsKey(r.Channel))
            .Select(r =>
            {
                var probs = JsonSerializer.Deserialize<Dictionary<string, double>>(r.TechniquesJson) ?? [];
                var detected = r.Detected.Split(',', StringSplitOptions.RemoveEmptyEntries);
                using var spansDoc = JsonDocument.Parse(r.SpansJson);
                using var narrDoc = JsonDocument.Parse(r.NarrativesJson);
                using var targetsDoc = JsonDocument.Parse(r.TargetsJson);

                var analysis = PostAnalysisMapper.ToDomain(
                    r.Text,
                    r.Lang,
                    probs,
                    detected,
                    spansDoc.RootElement,
                    r.RelevantP,
                    narrDoc.RootElement,
                    targetsDoc.RootElement,
                    modelTag);

                return new NewsPostDto(
                    r.Id.Replace('/', '.'),
                    sourceMap[r.Channel],
                    r.Date,
                    r.Views,
                    r.TopicId,
                    analysis);
            })
            .OrderByDescending(n => n.PublishedAtKyiv)
            .ToList();

        _sourcesCache = sources;
        _topicsCache = topics;
        _newsCache = news;
    }

    private void LoadFallbackSeed()
    {
        var s1 = new Source("suspilnenews", "Суспільне Новини", SourceKind.TelegramChannel, SourceGroup.ImiWhite);
        var s2 = new Source("pravda_com_ua", "Українська правда", SourceKind.TelegramChannel, SourceGroup.ImiWhite);
        var s3 = new Source("truexanewsua", "Труха Україна", SourceKind.TelegramChannel, SourceGroup.Unlabeled);
        var s4 = new Source("legitimniy", "Легитимный", SourceKind.TelegramChannel, SourceGroup.OfficialList);

        _sourcesCache =
        [
            new(s1, new SqiScore(0.91, 0.89, 0.93), new SqiScore(0.91, 0.89, 0.93), 1820, 420, 0.00, 0.08, 0.42, true),
            new(s2, new SqiScore(0.87, 0.84, 0.90), new SqiScore(0.86, 0.83, 0.89), 1540, 380, 0.01, 0.12, 0.51, true),
            new(s3, new SqiScore(0.54, 0.49, 0.59), new SqiScore(0.52, 0.47, 0.57), 2150, 510, 0.18, 0.34, 0.39, true),
            new(s4, new SqiScore(0.19, 0.14, 0.24), new SqiScore(0.18, 0.13, 0.23), 640, 145, 0.98, 0.74, 0.89, true),
        ];

        _topicsCache =
        [
            new("T01", "Енергосистема та графіки відключень", ["енергетика", "Укренерго", "відключення"], DateTime.UtcNow.AddDays(-5), DateTime.UtcNow, 48, 12),
            new("T02", "Мобілізація та оновлення облікових даних", ["ТЦК", "мобілізація", "Резерв+"], DateTime.UtcNow.AddDays(-7), DateTime.UtcNow, 64, 15),
        ];

        _newsCache =
        [
            new("suspilnenews.101", s1, DateTime.UtcNow.AddHours(-3), 42500, "T01",
                PostAnalysisMapper.HeuristicFallback("Укренерго повідомило про стан енергосистеми та обсяги імпорту електроенергії з країн ЄС.")),
            new("legitimniy.202", s4, DateTime.UtcNow.AddHours(-2), 91000, "T02",
                PostAnalysisMapper.HeuristicFallback("Влада знову мовчить, а насправді все давно вирішено. ТЦК хапають людей на вулицях, як людолови, катастрофа неминуча.")),
        ];
    }

    private static SqiScore ToSqiScore(double? rawVal, double? rawLo, double? rawHi)
    {
        var v = Math.Clamp((rawVal ?? 50.0) / 100.0, 0.0, 1.0);
        var lo = Math.Clamp(Math.Min(v, (rawLo ?? v * 100.0) / 100.0), 0.0, v);
        var hi = Math.Clamp(Math.Max(v, (rawHi ?? v * 100.0) / 100.0), v, 1.0);
        return new SqiScore(v, lo, hi);
    }
}
