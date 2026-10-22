using Microsoft.JSInterop;

namespace Prizma.Web.Demo;

/// <summary>
/// Тема інтерфейсу (перемикач ☀ / ☾ у шапці): темна — типова, світла — на вибір. Вибір зберігається в cookie
/// <c>pz_theme</c>: сервер читає її під час першого рендеру (App.razor → атрибут <c>data-theme</c> на &lt;html&gt;),
/// тож сторінка одразу відкривається в потрібній темі без «блимання». Перемикання — без перезавантаження.
/// </summary>
public sealed class UiTheme(IJSRuntime js)
{
    public const string Cookie = "pz_theme";
    public const string DarkCode = "dark";
    public const string LightCode = "light";

    public bool Light { get; private set; }
    public event Action? Changed;

    public static string Normalize(string? code) => code == LightCode ? LightCode : DarkCode;

    /// <summary>Початкове значення з cookie (передає Routes.razor).</summary>
    public void Init(string? code) => Light = Normalize(code) == LightCode;

    public async Task SetAsync(bool light)
    {
        if (light == Light) return;
        Light = light;
        await js.InvokeVoidAsync("prizma.setTheme", light ? LightCode : DarkCode);
        Changed?.Invoke();
    }
}
