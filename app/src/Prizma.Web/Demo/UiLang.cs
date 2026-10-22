using System.Globalization;
using Microsoft.AspNetCore.Components;
using Microsoft.JSInterop;

namespace Prizma.Web.Demo;

/// <summary>
/// Мова інтерфейсу (перемикач UA / EN у шапці). Вибір — у cookie <c>pz_lang</c>; сервер читає її під час першого
/// рендеру (App.razor → Routes) і ставить культуру запиту (дати, числа). Перемикання перезавантажує сторінку,
/// щоб усі блоки перебудувались. У компонентах: <c>@L["Текст"]</c>, з параметрами — <c>@L.F("{0} постів", n)</c>.
/// </summary>
public sealed class UiLang(IJSRuntime js, NavigationManager nav)
{
    public const string Cookie = "pz_lang";
    public const string UkCode = "uk";
    public const string EnCode = "en";

    public bool En { get; private set; }
    public string Code => En ? EnCode : UkCode;
    public CultureInfo Culture => CultureInfo.GetCultureInfo(En ? "en-US" : "uk-UA");

    public static string Normalize(string? code) => code == EnCode ? EnCode : UkCode;

    public void Init(string? code) => En = Normalize(code) == EnCode;

    /// <summary>Переклад напису (ключ — українська фраза).</summary>
    public string this[string uk] => En ? I18n.En(uk) : uk;

    /// <summary>Переклад шаблону з параметрами: <c>L.F("{0} постів", n)</c>.</summary>
    public string F(string ukFormat, params object?[] args) => string.Format(Culture, this[ukFormat], args);

    public async Task SetAsync(bool en)
    {
        if (en == En) return;
        await js.InvokeVoidAsync("prizma.setLang", en ? EnCode : UkCode);
        nav.NavigateTo(nav.Uri, forceLoad: true);
    }
}
