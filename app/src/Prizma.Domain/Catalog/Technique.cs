namespace Prizma.Domain.Catalog;

/// <summary>Техніка маніпуляції з таксономії UNLP 2025. Код збігається з Python-частиною (prizma.data.unlp).</summary>
public sealed record Technique(string Code, string Name, string Description)
{
    public static readonly IReadOnlyList<Technique> All =
    [
        new("loaded_language", "Емоційна лексика", "Слова з сильним емоційним забарвленням замість нейтральних, щоб викликати реакцію, а не міркування."),
        new("glittering_generalities", "Блискучі узагальнення", "Гучні позитивні слова без конкретного змісту: «свобода», «справедливість», «велика перемога»."),
        new("euphoria", "Ейфорія", "Нагнітання радості й тріумфу, щоб читач не ставив питань."),
        new("appeal_to_fear", "Апеляція до страху", "Залякування наслідками, щоб підштовхнути до певної думки чи дії."),
        new("fud", "Страх, невизначеність, сумнів", "Посіяти сумнів і тривогу без конкретних фактів."),
        new("bandwagon", "Ефект натовпу", "«Усі вже зрозуміли», «більшість за» — тиск уявною більшістю."),
        new("cliche", "Кліше", "Заїжджені фрази, що підміняють аргументи й гасять обговорення."),
        new("whataboutism", "«А у вас...»", "Відповідь на критику зустрічним звинуваченням замість відповіді по суті."),
        new("cherry_picking", "Вибіркові факти", "Окремі факти, подані як загальне правило; незручні факти пропущено."),
        new("straw_man", "Солом'яне опудало", "Спростування спотвореної, спрощеної версії чужої позиції замість справжньої."),
    ];

    private static readonly Dictionary<string, Technique> ByCode = All.ToDictionary(t => t.Code);

    /// <summary>Техніка за кодом; невідомий код (нова версія моделі) не ламає інтерфейс.</summary>
    public static Technique Get(string code) => ByCode.TryGetValue(code, out var t) ? t : new(code, code, "");
}
