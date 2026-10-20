using Microsoft.Extensions.DependencyInjection;
using Prizma.Application.Abstractions;
using Prizma.Infrastructure.AppDb;
using Prizma.Infrastructure.ModelService;

namespace Prizma.Infrastructure;

/// <summary>Реєстрація шару інфраструктури Prizma.Infrastructure (SQLite корпус + клієнт і шлюз сервісу моделей).</summary>
public static class DependencyInjection
{
    public static IServiceCollection AddPrizmaInfrastructure(
        this IServiceCollection services,
        string appDbPath,
        string modelServiceUrl = "http://127.0.0.1:8077/")
    {
        services.AddSingleton(new AppDbReader(appDbPath));
        services.AddSingleton<ICorpusRepository, SqliteCorpusRepository>();

        services.AddHttpClient<ModelServiceClient>(client =>
        {
            client.BaseAddress = new Uri(modelServiceUrl);
            client.Timeout = TimeSpan.FromSeconds(120);
        });

        services.AddScoped<ITextAnalysisGateway, ModelAnalysisGateway>();

        return services;
    }
}
