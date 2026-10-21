using Prizma.Domain.Analysis;
using Prizma.Domain.Sources;

namespace Prizma.Web.Demo;

/// <summary>
/// Граф поширення сюжетів (крок 09, v2): каскади тем за вибраний період — пости Telegram і статті сайтів, що мають тему.
/// Усі числа рахуються з тих самих даних, що й мапа; корпусні значення (build_diffusion_graph.py) — лише довідка.
/// Метод той самий, що в research/09_diffusion_graph/build_diffusion_graph.py:
///   • каскад — тема з ≥ 3 джерелами; враховується перша поява кожного джерела;
///   • батько джерела, що приєдналося: те саме фото раніше в джерела з каскаду (photo, сильний доказ) → найближча
///     раніша поява в межах 24 год (temporal — лише збіг у часі, не доказ запозичення) → перше джерело (late);
///     пересилань (fwd_from) у базі застосунку немає;
///   • віральність Вінера за правилом «найближчий раніший» — верхня межа (великий сюжет стає ланцюжком); нижня — дерево
///     лише з ребрами-доказами (решта приєднується до першої появи, «зірка» v ≈ 2);
///   • частку першоджерела порівнюємо з очікуваною при випадковому порядку (Σ 1/m): «перший серед спостережуваних»
///     ≠ справжнє першоджерело, а джерело, що бере участь у великих каскадах, рідше буває першим випадково;
///   • маніпулятивність — «модель виявила хоча б одну техніку»; для статей (модель ще перевіряється) не рахується.
/// </summary>
public static class DiffusionGraphStats
{
    public const int MinSources = 3;
    public const double WindowMinutes = 24 * 60;
    public const double BurstMinutes = 15;

    public enum EdgeFilter { All, Manipulative, CrossLang, PhotoPdq, Sites }
    public enum FlowDirectionFilter { Both, OutgoingOnly, IncomingOnly }
    public enum DensityMode { Backbone, Medium, Full }
    public enum EdgeKind { Root, Photo, Temporal, Late }

    public sealed record ChannelDiffusionNode(
        string Handle, string Name, SourceGroup Group, bool IsSite,
        int CascadesParticipated, int OriginatorCount, int EarlyWaveCount,
        double OriginatorShare, double ExpectedShare, double? Lift,
        double? MedianLagMinutes, double? ManipulativePickupShare,
        int PhotoReuseCount, int CrossLangBridgeCount,
        int OutDegree, int InDegree, double WeightedOutFlow, double WeightedInFlow,
        double X, double Y, double Radius, DiffusionCorpusSource? Corpus);

    public sealed record DiffusionEdge(
        string SourceHandle, string TargetHandle, string SourceName, string TargetName,
        SourceGroup SourceGroup, SourceGroup TargetGroup, bool InvolvesSite,
        int CascadeCount, int ManipulativeCascadeCount, int CrossLangCount, int PhotoPdqCount, int TemporalCount, int LateCount,
        int Burst15MinCount, double MedianLagMinutes, double Strength, IReadOnlyList<string> SharedTopicIds);

    public sealed record CascadeNodeStep(
        int OrderIndex, string NewsId, string SourceHandle, string SourceName, SourceGroup Group, bool IsSite,
        DateTime PublishedAt, double LagFromRootMinutes, double LagFromParentMinutes,
        string? ParentNewsId, string? ParentSourceHandle, string? ParentSourceName, int Depth, string Lang,
        EdgeKind Edge, bool IsCrossLangJump, bool IsPhotoReuse, bool IsBurst15Min,
        bool Manip, int TechniqueCount, RiskLevel Risk, IReadOnlyList<string> TechniqueCodes, string Headline);

    public sealed record TopicCascadeSummary(
        string TopicId, string TopicTitle, string KeywordsLine, int NodeCount, int UniqueChannels, int SiteCount,
        int MaxDepth, double StructuralVirality, double ViralityEvidence, double DurationMinutes, int Burst15MinCount, int CrossLangJumpCount,
        int PhotoPdqReuseCount, bool RootManip, double? JoinManipShare,
        string OriginatorHandle, string OriginatorName, SourceGroup OriginatorGroup, bool OriginatorIsSite,
        IReadOnlyList<CascadeNodeStep> Steps);

    public sealed record GroupDiffusionSummary(
        SourceGroup Group, string Label, int ChannelCount, int SiteCount, int Participations,
        double OriginatorShare, double ExpectedShare, double? Lift, double? MedianLagMinutes, double? ManipPickupShare,
        int PhotoEdgesIn, int TotalOutEdges, int TotalInEdges, DiffusionCorpusGroup? Corpus);

    public sealed record DiffusionGraphSnapshot(
        int TotalCascades, int TotalDirectedEdges, int EdgesPhoto, int EdgesTemporal, int EdgesLate,
        int TotalCrossLangJumps, int TotalPhotoPdqMatches, int TotalCoordinatedBursts, double? MeanStructuralVirality,
        double? MeanViralityEvidence,
        int CascadesWithSites, int SiteRootCascades, int ItemsInPeriod, int ArticlesInCascades, double? LagGapMinutes,
        IReadOnlyList<ChannelDiffusionNode> Nodes, IReadOnlyList<DiffusionEdge> Edges,
        IReadOnlyList<TopicCascadeSummary> Cascades, IReadOnlyList<GroupDiffusionSummary> GroupSummaries,
        DiffusionCorpus? Corpus);

    private static readonly Lock CacheLock = new();
    private static (object News, object Articles, object Topics, DateTime From, DateTime To, DiffusionGraphSnapshot Snap)? _cache;

    /// <summary>Знімок за вибраний період (кешується, доки не змінилися дані чи період).</summary>
    public static DiffusionGraphSnapshot Build(DraftData data, PeriodState period)
    {
        var (from, to) = period.Range;
        lock (CacheLock)
        {
            if (_cache is { } c && ReferenceEquals(c.News, data.News) && ReferenceEquals(c.Articles, data.Articles)
                && ReferenceEquals(c.Topics, data.Topics) && c.From == from && c.To == to)
                return c.Snap;
        }
        var snap = Compute(data, period);
        lock (CacheLock) _cache = (data.News, data.Articles, data.Topics, from, to, snap);
        return snap;
    }

    private static DiffusionGraphSnapshot Compute(DraftData data, PeriodState period)
    {
        var items = period.Filter(data.News).Concat(period.Filter(data.Articles))
            .Where(n => !string.IsNullOrWhiteSpace(n.TopicId)).ToList();
        var sourceMap = data.Sources.ToDictionary(s => s.Source.Handle, StringComparer.OrdinalIgnoreCase);
        var topicMap = data.Topics.ToDictionary(t => t.Id, StringComparer.OrdinalIgnoreCase);
        var corpus = data.Diffusion;

        // 1. Каскади: тема з ≥ 3 джерелами
        var cascades = items
            .Where(n => sourceMap.ContainsKey(n.SourceHandle))
            .GroupBy(n => n.TopicId, StringComparer.OrdinalIgnoreCase)
            .Select(g => (Topic: topicMap.GetValueOrDefault(g.Key) ?? new DraftTopic(g.Key, g.OrderBy(n => n.Date).First().Title, []),
                          Items: g.OrderBy(n => n.Date).ToList()))
            .Where(x => x.Items.Select(n => n.SourceHandle).Distinct(StringComparer.OrdinalIgnoreCase).Count() >= MinSources)
            .Select(x => BuildTopicCascade(x.Topic, x.Items, sourceMap))
            .OrderByDescending(c => c.UniqueChannels).ThenByDescending(c => c.NodeCount)
            .ToList();

        // 2. Ребра A → B між джерелами (кожне приєднання — одне ребро від батька)
        var acc = new Dictionary<(string, string), EdgeAccumulator>();
        foreach (var c in cascades)
            foreach (var st in c.Steps.Where(s => s.ParentSourceHandle is not null))
            {
                var key = (st.ParentSourceHandle!, st.SourceHandle);
                if (!acc.TryGetValue(key, out var a)) acc[key] = a = new EdgeAccumulator(key.Item1, key.Item2);
                a.Count++;
                a.Lags.Add(st.LagFromParentMinutes);
                if (st.Manip && !st.IsSite) a.ManipCount++;
                if (st.IsCrossLangJump) a.CrossLangCount++;
                if (st.Edge == EdgeKind.Photo) a.PhotoCount++;
                if (st.Edge == EdgeKind.Temporal) a.TemporalCount++;
                if (st.Edge == EdgeKind.Late) a.LateCount++;
                if (st.IsBurst15Min) a.BurstCount++;
                if (a.Topics.Count < 8 && !a.Topics.Contains(c.TopicId)) a.Topics.Add(c.TopicId);
            }
        int maxCount = acc.Count > 0 ? acc.Values.Max(a => a.Count) : 1;
        var edges = acc.Values.Select(a =>
        {
            var src = sourceMap[a.Src];
            var dst = sourceMap[a.Dst];
            return new DiffusionEdge(src.Source.Handle, dst.Source.Handle, Label(src), Label(dst), src.Source.Group, dst.Source.Group,
                IsSite(src) || IsSite(dst), a.Count, a.ManipCount, a.CrossLangCount, a.PhotoCount, a.TemporalCount, a.LateCount,
                a.BurstCount, Math.Round(Median(a.Lags) ?? 0, 1), Math.Round((double)a.Count / maxCount, 3), a.Topics);
        }).OrderByDescending(e => e.CascadeCount).ThenBy(e => e.MedianLagMinutes).ToList();

        // 3. Вузли — джерела, що брали участь у каскадах періоду
        var nodes = BuildNodes(data.Sources, cascades, edges, corpus);

        // 4. Зведення за групами (сума по участях — як у звіті кроку 09)
        var steps = cascades.SelectMany(c => c.Steps.Select(s => (Cascade: c, Step: s))).ToList();
        var groups = new[] { SourceGroup.ImiWhite, SourceGroup.Unlabeled, SourceGroup.OfficialList }.Select(g =>
        {
            var gs = steps.Where(x => x.Step.Group == g).ToList();
            var gn = nodes.Where(n => n.Group == g).ToList();
            var joins = gs.Where(x => x.Step.OrderIndex > 1).ToList();
            var tgJoins = joins.Where(x => !x.Step.IsSite).ToList();
            double share = gs.Count > 0 ? gs.Count(x => x.Step.OrderIndex == 1) / (double)gs.Count : 0;
            double exp = gs.Count > 0 ? gs.Average(x => 1.0 / x.Cascade.Steps.Count) : 0;
            return new GroupDiffusionSummary(g, PoliticsStats.GroupName(g), gn.Count(n => !n.IsSite), gn.Count(n => n.IsSite), gs.Count,
                Math.Round(share * 100, 1), Math.Round(exp * 100, 1), exp > 0 && gs.Count > 0 ? Math.Round(share / exp, 2) : null,
                Median(joins.Select(x => x.Step.LagFromRootMinutes)) is { } m ? Math.Round(m, 1) : null,
                tgJoins.Count > 0 ? Math.Round(100.0 * tgJoins.Count(x => x.Step.Manip) / tgJoins.Count, 1) : null,
                joins.Count(x => x.Step.Edge == EdgeKind.Photo),
                gn.Sum(n => n.OutDegree), gn.Sum(n => n.InDegree), corpus?.Group(GroupKey(g)));
        }).ToList();

        double? imiLag = groups.First(g => g.Group == SourceGroup.ImiWhite).MedianLagMinutes;
        double? offLag = groups.First(g => g.Group == SourceGroup.OfficialList).MedianLagMinutes;

        return new DiffusionGraphSnapshot(
            TotalCascades: cascades.Count,
            TotalDirectedEdges: edges.Sum(e => e.CascadeCount),
            EdgesPhoto: edges.Sum(e => e.PhotoPdqCount),
            EdgesTemporal: edges.Sum(e => e.TemporalCount),
            EdgesLate: edges.Sum(e => e.LateCount),
            TotalCrossLangJumps: edges.Sum(e => e.CrossLangCount),
            TotalPhotoPdqMatches: edges.Sum(e => e.PhotoPdqCount),
            TotalCoordinatedBursts: edges.Sum(e => e.Burst15MinCount),
            MeanStructuralVirality: cascades.Count > 0 ? Math.Round(cascades.Average(c => c.StructuralVirality), 2) : null,
            MeanViralityEvidence: cascades.Count > 0 ? Math.Round(cascades.Average(c => c.ViralityEvidence), 2) : null,
            CascadesWithSites: cascades.Count(c => c.SiteCount > 0),
            SiteRootCascades: cascades.Count(c => c.OriginatorIsSite),
            ItemsInPeriod: items.Count,
            ArticlesInCascades: cascades.Sum(c => c.Steps.Count(s => s.IsSite)),
            LagGapMinutes: imiLag is { } il && offLag is { } ol ? Math.Round(ol - il, 0) : null,
            Nodes: nodes, Edges: edges, Cascades: cascades, GroupSummaries: groups, Corpus: corpus);
    }

    public static string GroupKey(SourceGroup g) => g switch
    {
        SourceGroup.ImiWhite => "imi_white",
        SourceGroup.OfficialList => "official_list",
        _ => "unlabeled",
    };

    public static bool IsSite(DraftSource s) => s.Source.Kind == SourceKind.Website;

    /// <summary>Підпис вузла: для сайту — домен (назви каналу й сайту одного видання збігаються).</summary>
    public static string Label(DraftSource s) => IsSite(s) ? s.Source.Handle.Replace("web:", "") : s.Source.Title;

    private static double? Median(IEnumerable<double> xs)
    {
        var l = xs.Order().ToList();
        if (l.Count == 0) return null;
        return l.Count % 2 == 1 ? l[l.Count / 2] : (l[l.Count / 2 - 1] + l[l.Count / 2]) / 2;
    }

    /// <summary>
    /// Квадратична крива Безьє між двома вузлами: починається на межі srcNode і закінчується за (r2 + padEnd)
    /// до центру цільового — стрілка не налізає на вузол.
    /// </summary>
    public static (string PathD, double MidX, double MidY) ComputeTrimmedBezier(
        double x1, double y1, double r1, double x2, double y2, double r2, double padEnd = 5.5)
    {
        double dx = x2 - x1, dy = y2 - y1;
        double dist = Math.Sqrt(dx * dx + dy * dy);
        if (dist < 1e-3)
            return ($"M {F(x1)} {F(y1)} L {F(x2)} {F(y2)}", x1, y1);
        double curveOffset = Math.Clamp(dist * 0.11, 14.0, 38.0);
        double nx = -dy / dist, ny = dx / dist;
        // прямі й зворотні ребра між тими самими вузлами не збігаються
        double mx = (x1 + x2) * 0.5 + nx * curveOffset * 0.45;
        double my = (y1 + y2) * 0.5 - Math.Abs(ny) * curveOffset * 0.75;
        double sdx = mx - x1, sdy = my - y1, sLen = Math.Max(1.0, Math.Sqrt(sdx * sdx + sdy * sdy));
        double startX = x1 + sdx / sLen * (r1 + 2.0), startY = y1 + sdy / sLen * (r1 + 2.0);
        double edx = x2 - mx, edy = y2 - my, eLen = Math.Max(1.0, Math.Sqrt(edx * edx + edy * edy));
        double endX = x2 - edx / eLen * (r2 + padEnd), endY = y2 - edy / eLen * (r2 + padEnd);
        double labelX = 0.25 * startX + 0.5 * mx + 0.25 * endX, labelY = 0.25 * startY + 0.5 * my + 0.25 * endY;
        return ($"M {F(startX)} {F(startY)} Q {F(mx)} {F(my)} {F(endX)} {F(endY)}", labelX, labelY);
    }

    private static string F(double v) => v.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture);

    private static TopicCascadeSummary BuildTopicCascade(DraftTopic topic, List<DraftNews> sorted, Dictionary<string, DraftSource> sourceMap)
    {
        // перша поява кожного джерела
        var first = sorted.GroupBy(n => n.SourceHandle, StringComparer.OrdinalIgnoreCase).Select(g => g.First())
            .OrderBy(n => n.Date).ToList();
        var t0 = first[0].Date;
        var parent = new int[first.Count];
        var depth = new int[first.Count];
        var kinds = new EdgeKind[first.Count];
        parent[0] = -1;
        for (int j = 1; j < first.Count; j++)
        {
            int p = -1;
            var kind = EdgeKind.Late;
            // те саме фото раніше в джерела каскаду (повтор фото: дата й канал першої появи)
            if (first[j].Photo is { } ph)
                for (int i = 0; i < j && p < 0; i++)
                    if (!sourceMap[first[i].SourceHandle].Source.Kind.Equals(SourceKind.Website)
                        && ph.FirstSeenWhere.StartsWith($"@{first[i].SourceHandle},", StringComparison.OrdinalIgnoreCase))
                        (p, kind) = (i, EdgeKind.Photo);
            if (p < 0)
            {
                for (int i = j - 1; i >= 0; i--)
                    if ((first[j].Date - first[i].Date).TotalMinutes <= WindowMinutes) { (p, kind) = (i, EdgeKind.Temporal); break; }
                if (p < 0) p = 0;
            }
            parent[j] = p;
            kinds[j] = kind;
            depth[j] = depth[p] + 1;
        }

        var steps = new List<CascadeNodeStep>(first.Count);
        for (int j = 0; j < first.Count; j++)
        {
            var it = first[j];
            var src = sourceMap[it.SourceHandle];
            var par = j > 0 ? first[parent[j]] : null;
            var parSrc = par is not null ? sourceMap[par.SourceHandle] : null;
            double lagRoot = (it.Date - t0).TotalMinutes;
            double lagPar = par is not null ? (it.Date - par.Date).TotalMinutes : 0;
            var det = it.Analysis.Detected.Select(d => d.Code).Distinct().ToList();
            steps.Add(new CascadeNodeStep(j + 1, it.Id, it.SourceHandle, Label(src), src.Source.Group, IsSite(src), it.Date,
                Math.Round(lagRoot, 1), Math.Round(lagPar, 1), par?.Id, par?.SourceHandle, parSrc is null ? null : Label(parSrc), depth[j],
                it.Analysis.Language, j == 0 ? EdgeKind.Root : kinds[j],
                par is not null && it.Analysis.Language != par.Analysis.Language, kinds[j] == EdgeKind.Photo,
                par is not null && lagPar <= BurstMinutes, det.Count > 0, det.Count, it.Analysis.Risk, det, it.Title));
        }

        var tgJoins = steps.Skip(1).Where(s => !s.IsSite).ToList();
        var root = steps[0];
        return new TopicCascadeSummary(topic.Id, topic.Title, string.Join(" · ", topic.Keywords), sorted.Count, first.Count,
            steps.Count(s => s.IsSite), depth.Max(), Math.Round(Wiener(parent), 2),
            // нижня межа: лише ребра з доказом (фото), решта — від першої появи («зірка»)
            Math.Round(Wiener(parent.Select((p, j) => j > 0 && kinds[j] != EdgeKind.Photo ? 0 : p).ToArray()), 2),
            Math.Round(steps[^1].LagFromRootMinutes, 0),
            steps.Count(s => s.IsBurst15Min), steps.Count(s => s.IsCrossLangJump), steps.Count(s => s.IsPhotoReuse),
            !root.IsSite && root.Manip, tgJoins.Count > 0 ? Math.Round(100.0 * tgJoins.Count(s => s.Manip) / tgJoins.Count, 0) : null,
            root.SourceHandle, root.SourceName, root.Group, root.IsSite, steps);
    }

    /// <summary>Структурна віральність (Goel et al., 2016): середня відстань між вузлами дерева.</summary>
    private static double Wiener(int[] parent)
    {
        int n = parent.Length;
        if (n < 2) return 0;
        var adj = Enumerable.Range(0, n).Select(_ => new List<int>()).ToArray();
        for (int i = 1; i < n; i++) { adj[i].Add(parent[i]); adj[parent[i]].Add(i); }
        long total = 0;
        var dist = new int[n];
        var q = new Queue<int>();
        for (int s = 0; s < n; s++)
        {
            Array.Fill(dist, -1);
            dist[s] = 0;
            q.Enqueue(s);
            while (q.Count > 0)
            {
                int u = q.Dequeue();
                foreach (int v in adj[u])
                    if (dist[v] < 0) { dist[v] = dist[u] + 1; total += dist[v]; q.Enqueue(v); }
            }
        }
        return (double)total / (n * (n - 1));
    }

    private static List<ChannelDiffusionNode> BuildNodes(IReadOnlyList<DraftSource> sources, List<TopicCascadeSummary> cascades,
        List<DiffusionEdge> edges, DiffusionCorpus? corpus)
    {
        var parts = cascades.SelectMany(c => c.Steps.Select(s => (Cascade: c, Step: s)))
            .GroupBy(x => x.Step.SourceHandle, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.ToList(), StringComparer.OrdinalIgnoreCase);
        var active = sources.Where(s => parts.ContainsKey(s.Source.Handle)).ToList();
        int maxPart = parts.Count > 0 ? parts.Values.Max(l => l.Count) : 1;

        var coords = new Dictionary<string, (double X, double Y)>(StringComparer.OrdinalIgnoreCase);
        foreach (var (g, x0, x1) in new[] { (SourceGroup.ImiWhite, 30.0, 315.0), (SourceGroup.Unlabeled, 352.0, 628.0), (SourceGroup.OfficialList, 665.0, 950.0) })
            Layout(active.Where(s => s.Source.Group == g).OrderByDescending(s => parts[s.Source.Handle].Count).ToList(), x0, x1, coords);

        return active.Select(s =>
        {
            var h = s.Source.Handle;
            var p = parts[h];
            var joins = p.Where(x => x.Step.OrderIndex > 1).ToList();
            var outE = edges.Where(e => e.SourceHandle.Equals(h, StringComparison.OrdinalIgnoreCase)).ToList();
            var inE = edges.Where(e => e.TargetHandle.Equals(h, StringComparison.OrdinalIgnoreCase)).ToList();
            int orig = p.Count(x => x.Step.OrderIndex == 1);
            double share = (double)orig / p.Count;
            double exp = p.Average(x => 1.0 / x.Cascade.Steps.Count);
            var (x, y) = coords.GetValueOrDefault(h, (490.0, 290.0));
            return new ChannelDiffusionNode(h, Label(s), s.Source.Group, IsSite(s), p.Count, orig,
                p.Count(x => x.Step.OrderIndex > 1 && x.Step.LagFromRootMinutes <= 60),
                Math.Round(share * 100, 1), Math.Round(exp * 100, 1), Math.Round(share / exp, 2),
                Median(joins.Select(x => x.Step.LagFromRootMinutes)) is { } m ? Math.Round(m, 1) : null,
                !IsSite(s) && joins.Count > 0 ? Math.Round(100.0 * joins.Count(x => x.Step.Manip) / joins.Count, 1) : null,
                inE.Sum(e => e.PhotoPdqCount), outE.Sum(e => e.CrossLangCount) + inE.Sum(e => e.CrossLangCount),
                outE.Count, inE.Count, outE.Sum(e => e.CascadeCount), inE.Sum(e => e.CascadeCount),
                Math.Round(x, 1), Math.Round(y, 1), Math.Round(6.0 + 8.0 * Math.Sqrt((double)p.Count / maxPart), 1),
                corpus?.Source(h));
        }).OrderByDescending(n => n.Lift ?? 0).ThenByDescending(n => n.CascadesParticipated).ToList();
    }

    /// <summary>Вузли групи — у підколонках по ≤ 9; сусідні підколонки зсунуті на півкроку, щоб підписи не збігалися.</summary>
    private static void Layout(List<DraftSource> group, double x0, double x1, Dictionary<string, (double, double)> coords)
    {
        int n = group.Count;
        if (n == 0) return;
        int cols = (int)Math.Ceiling(n / 9.0);
        int rows = (int)Math.Ceiling((double)n / cols);
        double yMin = 82, yMax = 512;
        double step = rows <= 1 ? 0 : (yMax - yMin) / (rows - 1 + (cols > 1 ? 0.5 : 0));
        for (int i = 0; i < n; i++)
        {
            int c = i % cols, r = i / cols;
            double x = cols == 1 ? (x0 + x1) / 2 : x0 + 40 + c * (x1 - x0 - 80) / (cols - 1);
            double y = rows <= 1 ? (yMin + yMax) / 2 : yMin + r * step + (c % 2 == 1 ? step / 2 : 0);
            coords[group[i].Source.Handle] = (x, y);
        }
    }

    private sealed class EdgeAccumulator(string src, string dst)
    {
        public string Src { get; } = src;
        public string Dst { get; } = dst;
        public int Count { get; set; }
        public int ManipCount { get; set; }
        public int CrossLangCount { get; set; }
        public int PhotoCount { get; set; }
        public int TemporalCount { get; set; }
        public int LateCount { get; set; }
        public int BurstCount { get; set; }
        public List<double> Lags { get; } = [];
        public List<string> Topics { get; } = [];
    }
}
