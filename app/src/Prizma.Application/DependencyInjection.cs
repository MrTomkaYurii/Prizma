using FluentValidation;
using Mediator;
using Microsoft.Extensions.DependencyInjection;
using Prizma.Application.Behaviors;

namespace Prizma.Application;

/// <summary>Реєстрація шару сценаріїв Prizma.Application (Mediator 3 + конвеєр валідації FluentValidation).</summary>
public static class DependencyInjection
{
    public static IServiceCollection AddPrizmaApplication(this IServiceCollection services)
    {
        services.AddMediator(options =>
        {
            options.Namespace = "Prizma.Application.Generated";
            options.ServiceLifetime = ServiceLifetime.Scoped;
        });

        services.AddValidatorsFromAssembly(typeof(DependencyInjection).Assembly);
        services.AddTransient(typeof(IPipelineBehavior<,>), typeof(ValidationBehavior<,>));

        return services;
    }
}
