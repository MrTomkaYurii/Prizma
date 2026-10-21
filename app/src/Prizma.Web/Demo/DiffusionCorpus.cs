using System.Text.Json;
using Prizma.Infrastructure.AppDb;

namespace Prizma.Web.Demo;

/// <summary>Корпусні показники джерела в каскадах (звіт build_diffusion_graph.py; частки — у відсотках).</summary>
public sealed record DiffusionCorpusSource(string Mode, int Cascades, double OriginatorShare, double? ShareLo, double? ShareHi,
    double ExpectedShare, double Lift, double? MedianLagMinutes, double? LagLo, double? LagHi, double? ManipPickupShare, bool ManipValidated);

/// <summary>Корпусні показники групи: частка першоджерела з 95 % бутстреп-інтервалом, очікувана при випадковому порядку, lift, затримка.</summary>
public sealed record DiffusionCorpusGroup(double OriginatorShare, double? ShareLo, double? ShareHi, double ExpectedShare,
    double Lift, double? LiftLo, double? LiftHi, double? MedianLagMinutes, double? LagLo, double? LagHi, double? ManipPickupShare);

/// <summary>Підсумок режиму корпусу: «telegram» (основне порівняння груп) або «with_sites» (з сайтами).</summary>
public sealed record DiffusionCorpusMode(int Cascades, int EdgesTotal, int Forward, int Photo, int Temporal, int Late,
    int CrossLang, int Bursts, double? MeanVirality, double? MeanViralityEvidence, DateTime? From, DateTime? To, IReadOnlyDictionary<string, DiffusionCorpusGroup> Groups);

/// <summary>Довідка з корпусу (усі каскади events_v2 за весь період збору) — не залежить від вибраного періоду.</summary>
public sealed class DiffusionCorpus
{
    public required string Run { get; init; }
    public required string Events { get; init; }
    public required IReadOnlyDictionary<string, DiffusionCorpusMode> Modes { get; init; }
    public required IReadOnlyDictionary<(string Mode, string Source), DiffusionCorpusSource> Sources { get; init; }

    /// <summary>Основний режим для каналів — «telegram» (без сайтів, порівнянний між групами); для сайтів — «with_sites».</summary>
    public DiffusionCorpusSource? Source(string handle) =>
        Sources.GetValueOrDefault(("telegram", handle)) ?? Sources.GetValueOrDefault(("with_sites", handle));

    public DiffusionCorpusMode? Telegram => Modes.GetValueOrDefault("telegram");
    public DiffusionCorpusMode? WithSites => Modes.GetValueOrDefault("with_sites");
    public DiffusionCorpusGroup? Group(string key) => Telegram?.Groups.GetValueOrDefault(key);

    public static DiffusionCorpus? Load(AppDbReader db, IReadOnlyDictionary<string, string> meta)
    {
        if (!meta.TryGetValue("diffusion_summary", out var json)) return null;
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        var modes = new Dictionary<string, DiffusionCorpusMode>();
        foreach (var m in root.GetProperty("modes").EnumerateObject())
        {
            var v = m.Value;
            var et = v.GetProperty("edges_by_type");
            var groups = new Dictionary<string, DiffusionCorpusGroup>();
            foreach (var g in v.GetProperty("groups").EnumerateObject())
            {
                if (!g.Value.TryGetProperty("expected_share_random", out _)) continue;  // diff_imi_minus_official
                var x = g.Value;
                groups[g.Name] = new(Pct(x, "originator_share") ?? 0, Ci(x, "originator_share_ci", 0, 100), Ci(x, "originator_share_ci", 1, 100),
                    Pct(x, "expected_share_random") ?? 0, Num(x, "lift") ?? 0, Ci(x, "lift_ci", 0), Ci(x, "lift_ci", 1),
                    Num(x, "median_lag_min"), Ci(x, "median_lag_min_ci", 0), Ci(x, "median_lag_min_ci", 1), Pct(x, "manip_pickup_share"));
            }
            DateTime? from = null, to = null;
            if (v.TryGetProperty("t1_range", out var r) && r.ValueKind == JsonValueKind.Array)
                (from, to) = (r[0].GetDateTime(), r[1].GetDateTime());
            modes[m.Name] = new(v.GetProperty("cascades").GetInt32(), v.GetProperty("edges_total").GetInt32(),
                et.GetProperty("forward").GetInt32(), et.GetProperty("photo").GetInt32(), et.GetProperty("temporal").GetInt32(),
                et.GetProperty("late").GetInt32(), v.GetProperty("cross_lang_edges").GetInt32(), v.GetProperty("burst_edges").GetInt32(),
                Num(v, "mean_virality"), Num(v, "mean_virality_evidence"), from, to, groups);
        }
        var sources = db.DiffusionSources().ToDictionary(r => (r.Mode, r.Source), r => new DiffusionCorpusSource(r.Mode, r.Cascades,
            r.OriginatorShare * 100, r.ShareLo * 100, r.ShareHi * 100, r.ExpectedShare * 100, r.Lift, r.MedianLag, r.LagLo, r.LagHi,
            r.ManipPickup * 100, r.ManipValidated));
        return new DiffusionCorpus
        {
            Run = root.GetProperty("run").GetString() ?? "", Events = root.GetProperty("events").GetString() ?? "",
            Modes = modes, Sources = sources,
        };
    }

    private static double? Num(JsonElement e, string p) =>
        e.TryGetProperty(p, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    private static double? Pct(JsonElement e, string p) => Num(e, p) * 100;

    private static double? Ci(JsonElement e, string p, int i, double scale = 1) =>
        e.TryGetProperty(p, out var v) && v.ValueKind == JsonValueKind.Array && v[i].ValueKind == JsonValueKind.Number ? v[i].GetDouble() * scale : null;
}
