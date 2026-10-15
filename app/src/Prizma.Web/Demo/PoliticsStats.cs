using Prizma.Domain.Analysis;
using Prizma.Domain.Catalog;
using Prizma.Domain.Sources;

namespace Prizma.Web.Demo;

/// <summary>Згадки актора як мішені: скільки разів і в якому тоні.</summary>
public sealed record ToneCount(int N, int Neg, int Neu, int Pos)
{
    public double NegShare => N == 0 ? 0 : Neg / (double)N;
    public double PosShare => N == 0 ? 0 : Pos / (double)N;
    public static ToneCount Of(IEnumerable<TargetMention> t)
    {
        var l = t.ToList();
        return new(l.Count, l.Count(x => x.Tone == Tone.Negative), l.Count(x => x.Tone == Tone.Neutral), l.Count(x => x.Tone == Tone.Positive));
    }
}

/// <summary>
/// Агрегати політичного шару для вкладок «Політична аналітика»: лише політичні пости (relevant_p ≥ 0,7), мішені й тон
/// від власного класифікатора (XLM-R, ансамбль 5 фолдів). Не орієнтація джерела — лише спостережуваний розподіл тону.
/// </summary>
public static class PoliticsStats
{
    public static readonly SourceGroup[] Groups = [SourceGroup.ImiWhite, SourceGroup.OfficialList, SourceGroup.Unlabeled];

    public static string GroupName(SourceGroup g) => g switch
    {
        SourceGroup.ImiWhite => "Білий список ІМІ",
        SourceGroup.OfficialList => "Переліки СБУ / РНБО",
        _ => "Без позначки",
    };

    public static string GroupColor(SourceGroup g) => g switch
    {
        SourceGroup.ImiWhite => "#8AB4F8",
        SourceGroup.OfficialList => "#FF5A36",
        _ => "#C9C9C2",
    };

    /// <summary>Мінімум згадок, з якого частку тону показуємо (менше — замало даних).</summary>
    public const int MinMentions = 10;

    public static IEnumerable<TargetMention> Mentions(IEnumerable<DraftNews> news, Actor a) =>
        news.SelectMany(n => n.Analysis.Targets).Where(t => t.Actor == a.Name);

    public static ToneCount Tone(IEnumerable<DraftNews> news, Actor a) => ToneCount.Of(Mentions(news, a));

    public static Dictionary<SourceGroup, ToneCount> ByGroup(DraftData data, Actor a) =>
        Groups.ToDictionary(g => g, g => Tone(data.PoliticalNews.Where(n => data.Source(n.SourceHandle).Source.Group == g), a));

    /// <summary>Ряд по днях для групи джерел: кількість згадок і частка негативу (null — замало згадок того дня).</summary>
    public static IReadOnlyList<(DateOnly Day, int N, double? Neg)> Daily(DraftData data, Actor a, SourceGroup? g, int days = 30)
    {
        var end = DateOnly.FromDateTime(data.Now);
        var news = data.PoliticalNews.Where(n => g is null || data.Source(n.SourceHandle).Source.Group == g);
        var byDay = news.GroupBy(n => DateOnly.FromDateTime(n.Date)).ToDictionary(x => x.Key, x => Tone(x, a));
        return Enumerable.Range(0, days).Select(i => end.AddDays(i - days + 1)).Select(d =>
        {
            var t = byDay.GetValueOrDefault(d) ?? new ToneCount(0, 0, 0, 0);
            return (d, t.N, t.N >= 3 ? (double?)t.NegShare : null);
        }).ToList();
    }
}
