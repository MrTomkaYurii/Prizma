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
}

public sealed record TopicRow(string Id, string Title, string Keywords, DateTime Start, DateTime End, int NPosts, int NSources);

/// <summary>Джерело: група еталону, SQI і SQI-E (шкала 0…100) з бета-інтервалами, асиметрія k3.</summary>
public sealed record SourceRow(
    string Channel, string Title, string Group, int Posts, double? Sqi, double? SqiLo, double? SqiHi,
    double? SqiE, double? SqiELo, double? SqiEHi, double? ShareRu, double? K3, double? SharePolitical, int WindowPosts);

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
        cmd.CommandText = """
            SELECT channel, title, "group", COALESCE(posts, 0), SQI, SQI_ci_lo, SQI_ci_hi, SQI_E, SQI_ci_lo_E, SQI_ci_hi_E,
                   share_ru, k3_sd, share_political, window_posts FROM sources
            """;
        using var r = cmd.ExecuteReader();
        var list = new List<SourceRow>();
        while (r.Read())
            list.Add(new(r.GetString(0), r.GetString(1), r.GetString(2), (int)r.GetDouble(3), D(r, 4), D(r, 5), D(r, 6),
                D(r, 7), D(r, 8), D(r, 9), D(r, 10), D(r, 11), D(r, 12), (int)r.GetDouble(13)));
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

    /// <summary>Пости з номером рядка більшим за <paramref name="afterRowId"/> (для підхоплення нових постів).</summary>
    public List<NewsRow> NewsSince(long afterRowId)
    {
        using var c = Open();
        var hasIngest = false;
        using (var info = c.CreateCommand())
        {
            info.CommandText = "SELECT 1 FROM pragma_table_info('news') WHERE name = 'ingested_at'";
            hasIngest = info.ExecuteScalar() is not null;
        }
        using var cmd = c.CreateCommand();
        cmd.CommandText = $"""
            SELECT id, channel, msg_id, date, text, views, lang, techniques, detected, spans, k1, relevant_p, narr_p,
                   narratives, targets, topic_id, photo_first_date, photo_first_channel, photo_first_msg, rowid,
                   {(hasIngest ? "ingested_at" : "NULL")} FROM news WHERE rowid > $after ORDER BY rowid
            """;
        cmd.Parameters.AddWithValue("$after", afterRowId);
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
            });
        return list;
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
