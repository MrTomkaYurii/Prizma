using MudBlazor.Services;
using Prizma.Web.Components;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddMudServices();
// ЧЕРНЕТКА: демо-аналізатор і вигадані дані для макетів сторінок; замінять запити через Application → Infrastructure
builder.Services.AddSingleton<Prizma.Web.Demo.DemoAnalyzer>();
builder.Services.AddSingleton<Prizma.Web.Demo.DraftData>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftCollections>();
builder.Services.AddScoped<Prizma.Web.Demo.DraftUser>();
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
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
