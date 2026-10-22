using Prizma.Infrastructure.AppDb;

namespace Prizma.Web.Demo;

/// <summary>
/// Кожні 20 с дочитує з бази застосунку пости, які дописав живий конвеєр (src/prizma/service/live.py),
/// і додає їх у дані сторінок — «Наживо» показує їх одразу. Так само — статті сайтів і спростування
/// живого циклу сайтів (src/prizma/service/web_live.py).
/// </summary>
public sealed class AppDbWatcher(DraftData data, AppDbReader db, ILogger<AppDbWatcher> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        if (!data.IsReal) return;
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(20));
        var known = data.Sources.Select(s => s.Source.Handle).ToHashSet();
        var changedSince = DateTime.UtcNow;
        var fcCounts = db.FactcheckCounts();
        while (await timer.WaitForNextTickAsync(ct))
        {
            try
            {
                var rows = db.NewsSince(data.LastRowId);
                if (rows.Count > 0)
                {
                    var fresh = rows.Where(r => known.Contains(r.Channel)).Select(r => RealData.ToNews(r, data.ModelVersion)).ToList();
                    data.Append(fresh, rows.Max(r => r.RowId));
                    log.LogInformation("Нових постів і статей від живого конвеєра: {Count}", fresh.Count);
                }
                var counts = db.FactcheckCounts();
                if (counts != fcCounts)
                {
                    RealData.LoadFactcheck(data, db);
                    log.LogInformation("Спростувань: {Refs}, збігів: {Matches}", counts.Refutations, counts.Matches);
                    fcCounts = counts;
                }
                var check = DateTime.UtcNow.AddMinutes(-2); // запас: пачку могли записати пізніше за її позначку часу
                var changed = db.NewsChanged(changedSince);
                if (changed.Count > 0)
                {
                    data.Replace(changed.Where(r => known.Contains(r.Channel)).Select(r => RealData.ToNews(r, data.ModelVersion)).ToList());
                    log.LogInformation("Оновлено постів: {Count}", changed.Count);
                }
                changedSince = check;
                // теми живого конвеєра (горизонт 72 год) — ключ поста в базі «канал/номер», у застосунку «канал.номер»
                var map = db.RecentUpdates(DateTime.UtcNow.AddHours(-80))
                    .ToDictionary(kv => kv.Key.Replace('/', '.'), kv => kv.Value);
                data.ApplyUpdates(RealData.Topics(db), map);
            }
            catch (Exception e)
            {
                log.LogWarning(e, "Не вдалося дочитати нові пости");
            }
        }
    }
}
