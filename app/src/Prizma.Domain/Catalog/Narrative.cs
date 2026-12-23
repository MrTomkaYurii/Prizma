namespace Prizma.Domain.Catalog;

/// <summary>Політичний наратив з кодової книги (configs/codebooks/codebook_v1.md).</summary>
public sealed record Narrative(string Code, string Title)
{
    public static readonly IReadOnlyList<Narrative> All =
    [
        new("N1", "Дискредитація України: влади, ЗСУ, інституцій"),
        new("N2", "Мобілізація і ТЦК — негативне ставлення до мобілізації як такої"),
        new("N3", "Посилення страхів, пов'язаних з війною"),
        new("N4", "Безнадійність опору, «мир на будь-яких умовах»"),
        new("N5", "Дискредитація Заходу й дипломатії"),
        new("N6", "Перекладання провини, «Росія — жертва»"),
        new("N7", "Звеличення Росії"),
        new("N8", "Приховані змови"),
        new("N9", "Недовіра до медіа"),
        new("N10", "Перебільшення успіхів, «перемога близько»"),
    ];

    private static readonly Dictionary<string, Narrative> ByCode = All.ToDictionary(n => n.Code);

    public static Narrative Get(string code) => ByCode.TryGetValue(code, out var n) ? n : new(code, code);
}
