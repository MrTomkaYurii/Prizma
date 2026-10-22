using Microsoft.Data.Sqlite;

namespace Prizma.Infrastructure.AppDb;

/// <summary>Пост з готовими результатами моделей (таблиця news бази, яку збирає research/08_app/export_app_db.py).</summary>
public sealed record NewsRow(
    string Id, string Channel, long MsgId, DateTime Date, string Text, int Views, string Lang,
    string TechniquesJson, string Detected, string SpansJson, double K1, double? RelevantP, double? NarrP,
    string NarrativesJson, string TargetsJson, string? TopicId,
    string? PhotoFirstDate, string? PhotoFirstChannel, long? PhotoFirstMsg)
{
    /// <summary>Номер рядка в базі: нові пости живого конвеєра мають більші номери.</summary>
    public long RowId { get; init; }
    /// <summary>Коли пост надійшов живим конвеєром (null — пакетний експорт).</summary>
    public DateTime? IngestedAt { get; init; }
    /// <summary>Тип: telegram — пост каналу, web — стаття сайту (крок 10).</summary>
    public string Kind { get; init; } = "telegram";
    /// <summary>Заголовок статті (лише для web).</summary>
    public string? ArticleTitle { get; init; }
    /// <summary>Адреса оригіналу статті (лише для web).</summary>
    public string? Url { get; init; }
}

/// <summary>Спростування фактчекера (крок 11): твердження без вердикту, вердикт із заголовка, посилання.</summary>
public sealed record RefutationRow(string Id, string Factchecker, DateTime Date, string Title, string Claim, string? Verdict,
    string Url, string? Lang);

/// <summary>Збіг «пост/стаття ↔ спростування»: схожість ембедінгів, частка спільних слів, чи пост вийшов після спростування.</summary>
public sealed record ClaimMatchRow(string RefId, string NewsId, double Score, double Overlap, bool After, string Stance = "");

/// <summary>Поля поста, які живий конвеєр може змінити пізніше: тема й повтор фото.</summary>
public sealed record RecentUpdate(string? TopicId, string? PhotoFirstDate, string? PhotoFirstChannel, long? PhotoFirstMsg);

/// <summary>Джерело в каскадах корпусу (research/09_diffusion_graph/build_diffusion_graph.py): частки 0…1, затримки в хвилинах.</summary>
public sealed record DiffusionSourceRow(string Mode, string Source, int Cascades, double OriginatorShare, double? ShareLo, double? ShareHi,
    double ExpectedShare, double Lift, double? MedianLag, double? LagLo, double? LagHi, double? ManipPickup, bool ManipValidated);

public sealed record TopicRow(string Id, string Title, string Keywords, DateTime Start, DateTime End, int NPosts, int NSources);

/// <summary>Джерело: група еталону, SQI і SQI-E (шкала 0…100) з бета-інтервалами, асиметрія k3.</summary>
public sealed record SourceRow(
    string Channel, string Title, string Group, int Posts, double? Sqi, double? SqiLo, double? SqiHi,
    double? SqiE, double? SqiELo, double? SqiEHi, double? ShareRu, double? K3, double? SharePolitical, int WindowPosts)
{
    /// <summary>telegram — канал, web — сайт (SQI сайту — за абзацами статей, research/10_online_media/site_sqi.py).</summary>
    public string Kind { get; init; } = "telegram";
    public string? Url { get; init; }
    /// <summary>Примітка експорту (для сайтів — одиниця агрегації, кількість статей і чи досить свіжих даних).</summary>
    public string? Notes { get; init; }
}

/// <summary>Читає базу застосунку (лише читання; моделі пишуть її в Python).</summary>
public sealed class AppDbReader(string path)
{
    public string Path { get; } = path;
    public bool Exists => File.Exists(Path);

    private SqliteConnection Open()
    {
        var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = Path, Mode = SqliteOpenMode.ReadOnly }.ToString());
        c.Open();
        return c;
    }

    public Dictionary<string, string> Meta()
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        cmd.CommandText = "SELECT key, value FROM meta";
        using var r = cmd.ExecuteReader();
        var d = new Dictionary<string, string>();
        while (r.Read()) d[r.GetString(0)] = r.GetString(1);
        return d;
    }

    public List<SourceRow> Sources()
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        var kind = HasColumn(c, "sources", "kind");
        cmd.CommandText = $"""
            SELECT channel, title, "group", COALESCE(posts, 0), SQI, SQI_ci_lo, SQI_ci_hi, SQI_E, SQI_ci_lo_E, SQI_ci_hi_E,
                   share_ru, k3_sd, share_political, COALESCE(window_posts, 0), {(kind ? "kind, url" : "NULL, NULL")}, notes FROM sources
            """;
        using var r = cmd.ExecuteReader();
        var list = new List<SourceRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.GetString(2), (int)r.GetDouble(3), D(r, 4), D(r, 5), D(r, 6),
                D(r, 7), D(r, 8), D(r, 9), D(r, 10), D(r, 11), D(r, 12), (int)r.GetDouble(13))
            {
                Kind = S(r, 14) ?? "telegram",
                Url = S(r, 15),
                Notes = S(r, 16),
            });
        return list;
    }

    public List<TopicRow> Topics()
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        cmd.CommandText = "SELECT id, title, keywords, start, \"end\", n_posts, n_sources FROM topics";
        using var r = cmd.ExecuteReader();
        var list = new List<TopicRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.IsDBNull(2) ? "" : r.GetString(2), Dt(r.GetString(3)), Dt(r.GetString(4)),
                r.GetInt32(5), r.GetInt32(6)));
        return list;
    }

    public List<NewsRow> News() => NewsSince(0);

    /// <summary>Пости, змінені живим конвеєром після <paramref name="changedAfterUtc"/> (фрагменти, фото).</summary>
    public List<NewsRow> NewsChanged(DateTime changedAfterUtc) =>
        Query("changed_at > $p", changedAfterUtc.ToString("yyyy-MM-ddTHH:mm:ss"), needColumn: "changed_at");

    /// <summary>Пости з номером рядка більшим за <paramref name="afterRowId"/> (для підхоплення нових постів).</summary>
    public List<NewsRow> NewsSince(long afterRowId) => Query("rowid > $p", afterRowId);

    private List<NewsRow> Query(string where, object p, string? needColumn = null)
    {
        using var c = Open();
        if (needColumn is not null)
        {
            using var chk = c.CreateCommand();
            chk.CommandText = $"SELECT 1 FROM pragma_table_info('news') WHERE name = '{needColumn}'";
            if (chk.ExecuteScalar() is null) return [];
        }
        var hasIngest = HasColumn(c, "news", "ingested_at");
        var hasKind = HasColumn(c, "news", "kind");
        using var cmd = c.CreateCommand();
        cmd.CommandText = $"""
            SELECT id, channel, msg_id, date, text, views, lang, techniques, detected, spans, k1, relevant_p, narr_p,
                   narratives, targets, topic_id, photo_first_date, photo_first_channel, photo_first_msg, rowid,
                   {(hasIngest ? "ingested_at" : "NULL")}, {(hasKind ? "kind, title, url" : "NULL, NULL, NULL")}
            FROM news WHERE {where} ORDER BY rowid
            """;
        cmd.Parameters.AddWithValue("$p", p);
        using var r = cmd.ExecuteReader();
        var list = new List<NewsRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.GetInt64(2), Dt(r.GetString(3)), r.GetString(4), r.GetInt32(5),
                r.IsDBNull(6) ? "?" : r.GetString(6), r.GetString(7), r.IsDBNull(8) ? "" : r.GetString(8), r.GetString(9),
                r.GetDouble(10), D(r, 11), D(r, 12), r.GetString(13), r.GetString(14), S(r, 15), S(r, 16), S(r, 17),
                r.IsDBNull(18) ? null : (long)r.GetDouble(18))
            {
                RowId = r.GetInt64(19),
                IngestedAt = r.IsDBNull(20) ? null : Dt(r.GetString(20)),
                Kind = S(r, 21) ?? "telegram",
                ArticleTitle = S(r, 22),
                Url = S(r, 23),
            });
        return list;
    }

    /// <summary>Тема кожного поста, новішого за <paramref name="sinceUtc"/> (теми живого конвеєра змінюються щоцикл).</summary>
    public Dictionary<string, RecentUpdate> RecentUpdates(DateTime sinceUtc)
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        cmd.CommandText = "SELECT id, topic_id, photo_first_date, photo_first_channel, photo_first_msg FROM news WHERE date >= $since";
        cmd.Parameters.AddWithValue("$since", sinceUtc.ToString("yyyy-MM-ddTHH:mm:ss"));
        using var r = cmd.ExecuteReader();
        var d = new Dictionary<string, RecentUpdate>();
        while (r.Read())
            d[r.GetString(0)] = new(S(r, 1), S(r, 2), S(r, 3), r.IsDBNull(4) ? null : (long)r.GetDouble(4));
        return d;
    }

    /// <summary>Спростування фактчекерів (порожньо, якщо база ще без кроку 11).</summary>
    public List<RefutationRow> Refutations()
    {
        using var c = Open();
        if (!HasTable(c, "refutations")) return [];
        using var cmd = c.CreateCommand();
        cmd.CommandText = "SELECT id, factchecker, date, COALESCE(title, ''), COALESCE(claim, ''), verdict, url, lang FROM refutations";
        using var r = cmd.ExecuteReader();
        var list = new List<RefutationRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), Dt(r.GetString(2)), r.GetString(3), r.GetString(4), S(r, 5), r.GetString(6), S(r, 7)));
        return list;
    }

    /// <summary>Корпусні показники джерел у каскадах поширення (крок 09; порожньо, якщо база без них).</summary>
    public List<DiffusionSourceRow> DiffusionSources()
    {
        using var c = Open();
        if (!HasTable(c, "diffusion_sources")) return [];
        using var cmd = c.CreateCommand();
        cmd.CommandText = """
            SELECT mode, source, cascades, originator_share, share_lo, share_hi, expected_share, lift, median_lag_min,
                   lag_lo, lag_hi, manip_pickup_share, manip_validated FROM diffusion_sources
            """;
        using var r = cmd.ExecuteReader();
        var list = new List<DiffusionSourceRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.GetInt32(2), r.GetDouble(3), D(r, 4), D(r, 5), r.GetDouble(6),
                r.GetDouble(7), D(r, 8), D(r, 9), D(r, 10), D(r, 11), r.GetInt64(12) == 1));
        return list;
    }

    /// <summary>Кількість спростувань і збігів — щоб перечитувати їх лише тоді, коли живий цикл сайтів дописав нові.</summary>
    public (long Refutations, long Matches) FactcheckCounts()
    {
        using var c = Open();
        if (!HasTable(c, "refutations")) return (0, 0);
        using var cmd = c.CreateCommand();
        cmd.CommandText = HasTable(c, "claim_matches")
            ? "SELECT (SELECT COUNT(*) FROM refutations), (SELECT COUNT(*) FROM claim_matches)"
            : "SELECT (SELECT COUNT(*) FROM refutations), 0";
        using var r = cmd.ExecuteReader();
        r.Read();
        return (r.GetInt64(0), r.GetInt64(1));
    }

    /// <summary>Збіги «пост/стаття ↔ спростування» (прототип пошуку, крок 11).</summary>
    public List<ClaimMatchRow> ClaimMatches()
    {
        using var c = Open();
        if (!HasTable(c, "claim_matches")) return [];
        using var cmd = c.CreateCommand();
        // stance (spread / debunk) — з claim_matches_v1 (крок 11); у старих базах колонки немає
        var stance = HasColumn(c, "claim_matches", "stance") ? "COALESCE(stance, '')" : "''";
        cmd.CommandText = $"SELECT ref_id, news_id, score, COALESCE(overlap, 0), after, {stance} FROM claim_matches";
        using var r = cmd.ExecuteReader();
        var list = new List<ClaimMatchRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.GetDouble(2), r.GetDouble(3), r.GetInt64(4) == 1, r.GetString(5)));
        return list;
    }

    private static bool HasColumn(SqliteConnection c, string table, string col)
    {
        using var chk = c.CreateCommand();
        chk.CommandText = $"SELECT 1 FROM pragma_table_info('{table}') WHERE name = '{col}'";
        return chk.ExecuteScalar() is not null;
    }

    private static bool HasTable(SqliteConnection c, string table)
    {
        using var chk = c.CreateCommand();
        chk.CommandText = $"SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = '{table}'";
        return chk.ExecuteScalar() is not null;
    }

    private static double? D(SqliteDataReader r, int i) => r.IsDBNull(i) ? null : r.GetDouble(i);
    private static string? S(SqliteDataReader r, int i) => r.IsDBNull(i) ? null : r.GetString(i);

    /// <summary>Дати в базі — ISO з поясом UTC; в інтерфейсі показуємо київський час.</summary>
    private static DateTime Dt(string s)
    {
        var utc = DateTimeOffset.Parse(s, System.Globalization.CultureInfo.InvariantCulture).UtcDateTime;
        return TimeZoneInfo.ConvertTimeFromUtc(utc, Kyiv);
    }

    private static readonly TimeZoneInfo Kyiv = TimeZoneInfo.FindSystemTimeZoneById("Europe/Kyiv");
}
