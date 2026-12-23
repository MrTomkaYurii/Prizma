namespace Prizma.Domain.Catalog;

/// <summary>Мішень-актор з кодової книги v2 (configs/codebooks/codebook_v2.md): на кого спрямовано текст.</summary>
public sealed record Actor(string Code, string Name, string Examples)
{
    public static readonly IReadOnlyList<Actor> All =
    [
        new("A1", "Президент і ОП", "Зеленський, Офіс Президента"),
        new("A2", "Уряд і держоргани", "Кабмін, міністерства, НБУ, митниця"),
        new("A3", "Рада й політики", "депутати, фракції, опозиційні політики"),
        new("A4", "Сили оборони / ТЦК", "ЗСУ, ТЦК, ССО, Генштаб, командири"),
        new("A5", "Правоохоронці й суди", "СБУ, НАБУ, САП, прокуратура, суди"),
        new("A6", "Суспільство", "«українці», волонтери, активісти, медіа, біженці"),
        new("A7", "США", "адміністрація, Конгрес, політики США"),
        new("A8", "ЄС і НАТО", "ЄС, Єврокомісія, країни Європи, НАТО"),
        new("A9", "Росія", "Кремль, Путін, армія РФ, окупаційна влада"),
        new("A10", "Інші держави", "Китай, Іран, Білорусь, ООН, МАГАТЕ"),
    ];

    private static readonly Dictionary<string, Actor> ByCode = All.ToDictionary(a => a.Code);
    private static readonly Dictionary<string, Actor> ByName = All.ToDictionary(a => a.Name);

    public static Actor? Get(string code) => ByCode.GetValueOrDefault(code);
    public static Actor? FromName(string name) => ByName.GetValueOrDefault(name);
}
