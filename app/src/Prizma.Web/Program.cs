using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using MudBlazor.Services;
using Prizma.Application;
using Prizma.Infrastructure;
using Prizma.Web.Components;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddMudServices();

// Вхід через Google (OAuth). Ключі — у user-secrets (Authentication:Google:ClientId / ClientSecret), не в репозиторії.
// Без ключів — чернетковий вхід, як раніше. Реєстрація = перший вхід через Google; суперадмін — за поштою акаунта.
var googleId = builder.Configuration["Authentication:Google:ClientId"];
var googleSecret = builder.Configuration["Authentication:Google:ClientSecret"];
Prizma.Web.Demo.AuthInfo.GoogleEnabled = !string.IsNullOrWhiteSpace(googleId) && !string.IsNullOrWhiteSpace(googleSecret);
Prizma.Web.Demo.AuthInfo.Public = Environment.GetEnvironmentVariable("PRIZMA_PUBLIC") == "1";  // доступ з інтернету
var auth = builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(o =>
    {
        o.LoginPath = "/login";
        o.ExpireTimeSpan = TimeSpan.FromDays(30);
        o.SlidingExpiration = true;
        o.Cookie.Name = "pz_auth";
    });
if (Prizma.Web.Demo.AuthInfo.GoogleEnabled)
    auth.AddGoogle(o =>
    {
        o.ClientId = googleId!;
        o.ClientSecret = googleSecret!;
        o.ClaimActions.MapJsonKey("picture", "picture");
    });
builder.Services.AddAuthorization();
builder.Services.AddCascadingAuthenticationState();
Prizma.Web.Demo.I18n.Load(builder.Environment.ContentRootPath);  // переклади інтерфейсу: i18n/en.json

var prizmaHome = Environment.GetEnvironmentVariable("PRIZMA_HOME") ?? @"C:\prizma";
var mediaDir = Path.Combine(prizmaHome, "data", "telegram", "media");
Prizma.Web.Demo.RealData.MediaRoot = Directory.Exists(mediaDir) ? mediaDir : null;
Prizma.Web.Demo.LocalStore.Dir = Path.Combine(prizmaHome, "data", "app", "user");
var appDb = builder.Configuration["AppDb:Path"] is { Length: > 0 } cfgPath ? cfgPath
    : Directory.Exists(Path.Combine(prizmaHome, "data", "app"))
        ? Directory.GetFiles(Path.Combine(prizmaHome, "data", "app"), "app_v*.sqlite")
            .OrderBy(f => int.TryParse(Path.GetFileNameWithoutExtension(f)[5..], out var v) ? v : 0).LastOrDefault() ?? ""
        : "";
var modelServiceUrl = builder.Configuration["ModelService:Url"] ?? "http://127.0.0.1:8077/";

// Clean Architecture: шар сценаріїв (Mediator 3 + FluentValidation) та шар інфраструктури (SQLite + сервіс моделей)
builder.Services.AddPrizmaApplication();
builder.Services.AddPrizmaInfrastructure(appDb, modelServiceUrl);

builder.Services.AddSingleton<Prizma.Web.Demo.DemoAnalyzer>();
builder.Services.AddHostedService<Prizma.Web.Demo.AppDbWatcher>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftData>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftCollections>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftUser>();
builder.Services.AddScoped<Prizma.Web.Demo.PeriodState>();
builder.Services.AddScoped<Prizma.Web.Demo.UiMode>();  // режим «Простий / Аналітик»
builder.Services.AddScoped<Prizma.Web.Demo.UiTheme>(); // тема «Темна / Світла»
builder.Services.AddScoped<Prizma.Web.Demo.UiLang>();  // мова інтерфейсу UA / EN
builder.Services.AddSingleton<Prizma.Web.Demo.ContentTranslations>();
builder.Services.AddSingleton<Prizma.Web.Demo.TechniqueLocalizations>(); // підсвітка за техніками на вимогу // переклад новин на вимогу (EN)
builder.Services.AddSingleton<Prizma.Web.Demo.DraftComments>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftSourceQueue>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftNotifications>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftFeedback>();

var app = builder.Build();

// За тунелем (cloudflared на цьому ж комп'ютері): справжня схема https і адреса клієнта — із заголовків X-Forwarded-*
if (Prizma.Web.Demo.AuthInfo.Public)
    app.UseForwardedHeaders(new Microsoft.AspNetCore.Builder.ForwardedHeadersOptions
    {
        ForwardedHeaders = Microsoft.AspNetCore.HttpOverrides.ForwardedHeaders.XForwardedFor | Microsoft.AspNetCore.HttpOverrides.ForwardedHeaders.XForwardedProto,
    });

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error", createScopeForErrors: true);
    app.UseHsts();
}
app.UseStatusCodePagesWithReExecute("/not-found", createScopeForStatusCodePages: true);
app.UseHttpsRedirection();

// Культура запиту (дати, числа) — з cookie pz_lang: uk-UA типово, en-US для англійської
var localization = new RequestLocalizationOptions()
    .SetDefaultCulture("uk-UA").AddSupportedCultures("uk-UA", "en-US").AddSupportedUICultures("uk-UA", "en-US");
localization.RequestCultureProviders.Insert(0, new Microsoft.AspNetCore.Localization.CustomRequestCultureProvider(ctx =>
    Task.FromResult<Microsoft.AspNetCore.Localization.ProviderCultureResult?>(
        new(ctx.Request.Cookies[Prizma.Web.Demo.UiLang.Cookie] == Prizma.Web.Demo.UiLang.EnCode ? "en-US" : "uk-UA"))));
app.UseRequestLocalization(localization);

app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

// Вхід / вихід (звичайні HTTP-адреси: OAuth-перенаправлення не працює всередині з'єднання Blazor)
app.MapGet("/auth/google", (string? returnUrl) => Prizma.Web.Demo.AuthInfo.GoogleEnabled
    ? Results.Challenge(new AuthenticationProperties { RedirectUri = Prizma.Web.Demo.AuthInfo.SafeReturn(returnUrl) }, ["Google"])
    : Results.Redirect("/login"));
app.MapGet("/auth/logout", async (HttpContext ctx) =>
{
    await ctx.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
    return Results.Redirect("/");
});

app.MapStaticAssets();
if (Directory.Exists(mediaDir))  // фото постів Telegram (лише читання)
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(mediaDir),
        RequestPath = "/media",
        OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "public,max-age=86400",
    });
if (app.Environment.IsDevelopment())  // написи без англійського перекладу (для дописування i18n/en.json)
    app.MapGet("/dev/i18n-missing", () => Results.Text(string.Join("\n", Prizma.Web.Demo.I18n.Missing.Keys.Order())));
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
