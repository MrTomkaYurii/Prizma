namespace Prizma.Web.Demo;

/// <summary>Стан входу через Google: чи задано ключі OAuth (user-secrets) і безпечна адреса повернення після входу.</summary>
public static class AuthInfo
{
    public static bool GoogleEnabled { get; set; }

    /// <summary>
    /// Публічний режим (PRIZMA_PUBLIC=1, доступ з інтернету): чернеткового входу немає, гість — читач,
    /// суперадмін — лише після входу через Google з поштою з superadmins.txt; особисті налаштування не спільні.
    /// </summary>
    public static bool Public { get; set; }

    /// <summary>Лише відносні адреси цього сайту (без «//» і схеми) — щоб посилання входу не перекидало на чужий сайт.</summary>
    public static string SafeReturn(string? url) =>
        !string.IsNullOrEmpty(url) && url.StartsWith('/') && !url.StartsWith("//") && !url.Contains('\\') ? url : "/me";
}
