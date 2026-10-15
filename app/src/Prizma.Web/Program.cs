using MudBlazor.Services;
using Prizma.Web.Components;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddMudServices();
// ЧЕРНЕТКА: демо-аналізатор і вигадані дані для макетів сторінок; замінять запити через Application → Infrastructure
// База застосунку з результатами моделей (research/08_app/export_app_db.py); якщо її немає — чернеткові дані
var prizmaHome = Environment.GetEnvironmentVariable("PRIZMA_HOME") ?? @"C:\prizma";
var mediaDir = Path.Combine(prizmaHome, "data", "telegram", "media");
Prizma.Web.Demo.RealData.MediaRoot = Directory.Exists(mediaDir) ? mediaDir : null;
Prizma.Web.Demo.LocalStore.Dir = Path.Combine(prizmaHome, "data", "app", "user"); // дані користувача (локально)
var appDb = builder.Configuration["AppDb:Path"] is { Length: > 0 } cfgPath ? cfgPath
    : Directory.Exists(Path.Combine(Environment.GetEnvironmentVariable("PRIZMA_HOME") ?? @"C:\prizma", "data", "app"))
        ? Directory.GetFiles(Path.Combine(Environment.GetEnvironmentVariable("PRIZMA_HOME") ?? @"C:\prizma", "data", "app"), "app_v*.sqlite")
            .OrderBy(f => int.TryParse(Path.GetFileNameWithoutExtension(f)[5..], out var v) ? v : 0).LastOrDefault() ?? ""
        : ""; // найновіша база app_vN.sqlite
builder.Services.AddSingleton(new Prizma.Infrastructure.AppDb.AppDbReader(appDb));
builder.Services.AddSingleton<Prizma.Web.Demo.DemoAnalyzer>();
builder.Services.AddHostedService<Prizma.Web.Demo.AppDbWatcher>();
// Python-сервіс моделей (src/prizma/service/app.py): аналіз довільного тексту; адреса — ModelService:Url
builder.Services.AddHttpClient<Prizma.Infrastructure.ModelService.ModelServiceClient>(c =>
{
    c.BaseAddress = new Uri(builder.Configuration["ModelService:Url"] ?? "http://127.0.0.1:8077/");
    c.Timeout = TimeSpan.FromSeconds(120);
});
builder.Services.AddSingleton<Prizma.Web.Demo.DraftData>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftCollections>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftUser>();
builder.Services.AddScoped<Prizma.Web.Demo.PeriodState>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftComments>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftSourceQueue>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftNotifications>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftFeedback>();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error", createScopeForErrors: true);
    app.UseHsts();
}
app.UseStatusCodePagesWithReExecute("/not-found", createScopeForStatusCodePages: true);
app.UseHttpsRedirection();

app.UseAntiforgery();

app.MapStaticAssets();
if (Directory.Exists(mediaDir))  // фото постів Telegram (лише читання)
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(mediaDir),
        RequestPath = "/media",
        OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "public,max-age=86400",
    });
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
