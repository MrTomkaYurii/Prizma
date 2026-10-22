using System.Collections.Concurrent;
using Prizma.Domain.Analysis;
using Prizma.Infrastructure.ModelService;

namespace Prizma.Web.Demo;

/// <summary>
/// Підсвітка за техніками — на вимогу, коли новину відкрили (не в потоці, щоб не навантажувати GPU тисячами постів,
/// яких ніхто не відкриє). Сервіс моделей оцінює кожне речення моделлю технік і повертає для кожної знайденої техніки
/// речення, де вона явно виражена (POST /localize, кеш на боці сервісу); тут — ще й кеш у пам'яті застосунку.
/// Правило показу: колір = техніка; техніка без таких речень і без фраз — «у тексті загалом».
/// </summary>
public sealed class TechniqueLocalizations(ModelServiceClient service)
{
    private readonly ConcurrentDictionary<string, PostAnalysis> _cache = new();

    public PostAnalysis? Cached(string newsId) => _cache.GetValueOrDefault(newsId);

    /// <summary>Картка поста з доданими реченнями технік; null — сервіс недоступний (лишається поточна підсвітка).</summary>
    public async Task<PostAnalysis?> GetAsync(DraftNews n, CancellationToken ct = default)
    {
        if (_cache.TryGetValue(n.Id, out var a)) return a;
        var det = n.Analysis.Detected.Select(t => t.Code).ToList();
        if (det.Count == 0) return _cache[n.Id] = n.Analysis;
        var loc = await service.LocalizeAsync(n.Analysis.Text, det, n.IsArticle ? "article" : "post", ct);
        if (loc is null) return null;
        return _cache[n.Id] = Apply(n.Analysis, loc);
    }

    /// <summary>Докази техніки = її фрази (модель підсвітки) ∪ речення, де техніка явно виражена.</summary>
    public static PostAnalysis Apply(PostAnalysis a, IReadOnlyDictionary<string, List<double[]>> loc) => a with
    {
        Techniques = a.Techniques.Select(t => !t.Detected || !loc.TryGetValue(t.Code, out var ss) ? t : t with
        {
            Evidence = t.Evidence.Concat(ss.Where(x => x.Length >= 2 && x[1] > x[0])
                    .Select(x => new TextSpan((int)x[0], (int)x[1] - (int)x[0])))
                .Distinct().OrderBy(s => s.Start).ToList(),
        }).ToList(),
    };
}
