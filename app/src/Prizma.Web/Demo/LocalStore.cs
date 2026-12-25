using System.Text.Json;

namespace Prizma.Web.Demo;

/// <summary>
/// Локальне збереження даних користувача (JSON-файли в PRIZMA_HOME/data/app/user): закладки й добірки, коментарі,
/// відгуки про помилки моделі, профіль і налаштування. Поки користувач один — локальний; акаунти й БД — під час
/// розгортання. Запис атомарний (тимчасовий файл → заміна), щоб збій не зіпсував дані.
/// </summary>
public static class LocalStore
{
    /// <summary>Тека збереження; null — не зберігати (чернеткові дані).</summary>
    public static string? Dir { get; set; }

    private static readonly Lock Gate = new();
    private static readonly JsonSerializerOptions Opts = new() { WriteIndented = true };

    /// <summary>Особисті дані одного локального користувача: у публічному режимі не читаються й не пишуться (не спільні для всіх).</summary>
    private static readonly HashSet<string> Personal = ["profile", "collections", "period", "kind", "ui_mode", "welcome_closed"];

    [System.Diagnostics.CodeAnalysis.MemberNotNullWhen(false, nameof(Dir))]
    private static bool Skip(string name) => Dir is null || (AuthInfo.Public && Personal.Contains(name));

    public static T Load<T>(string name, Func<T> fallback)
    {
        if (Skip(name)) return fallback();
        var path = Path.Combine(Dir, name + ".json");
        try
        {
            lock (Gate)
                return File.Exists(path) ? JsonSerializer.Deserialize<T>(File.ReadAllText(path)) ?? fallback() : fallback();
        }
        catch (Exception e) when (e is IOException or JsonException)
        {
            return fallback();
        }
    }

    public static void Save<T>(string name, T value)
    {
        if (Skip(name)) return;
        lock (Gate)
        {
            Directory.CreateDirectory(Dir);
            var path = Path.Combine(Dir, name + ".json");
            var tmp = path + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(value, Opts));
            File.Move(tmp, path, overwrite: true);
        }
    }
}
