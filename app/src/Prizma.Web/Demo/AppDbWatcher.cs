using Prizma.Infrastructure.AppDb;

namespace Prizma.Web.Demo;

/// <summary>
/// Кожні 20 с дочитує з бази застосунку пости, які дописав живий конвеєр (src/prizma/service/live.py),
/// і додає їх у дані сторінок — «Наживо» показує їх одразу.
/// </summary>
public sealed class AppDbWatcher(DraftData data, AppDbReader db, ILogger<AppDbWatcher> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        if (!data.IsReal) return;
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(20));
        var known = data.Sources.Select(s => s.Source.Handle).ToHashSet();
        while (await timer.WaitForNextTickAsync(ct))
        {
            try
            {
                var rows = db.NewsSince(data.LastRowId);
                if (rows.Count == 0) continue;
                var fresh = rows.Where(r => known.Contains(r.Channel)).Select(r => RealData.ToNews(r, data.ModelVersion)).ToList();
                data.Append(fresh, rows.Max(r => r.RowId));
                log.LogInformation("Нових постів від живого конвеєра: {Count}", fresh.Count);
            }
            catch (Exception e)
            {
                log.LogWarning(e, "Не вдалося дочитати нові пости");
            }
        }
    }
}
