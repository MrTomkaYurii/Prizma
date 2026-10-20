using FluentValidation;
using Mediator;
using Prizma.Application.Abstractions;

namespace Prizma.Application.Analysis;

/// <summary>Команда завантаження та декомпозиції поста Telegram або веб-статті за URL.</summary>
public sealed record AnalyzeUrlCommand(string Url) : ICommand<UrlAnalysisOutcome>;

public sealed class AnalyzeUrlCommandValidator : AbstractValidator<AnalyzeUrlCommand>
{
    public AnalyzeUrlCommandValidator()
    {
        RuleFor(x => x.Url)
            .Cascade(CascadeMode.Stop)
            .NotEmpty().WithMessage("Вкажіть адресу поста або статті.")
            .Must(BeValidHttpUri).WithMessage("Некоректний формат URL. Підтримуються посилання http:// або https://.");
    }

    private static bool BeValidHttpUri(string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw)) return false;
        return Uri.TryCreate(raw.Trim(), UriKind.Absolute, out var uri)
               && (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps);
    }
}

public sealed class AnalyzeUrlCommandHandler(ITextAnalysisGateway gateway)
    : ICommandHandler<AnalyzeUrlCommand, UrlAnalysisOutcome>
{
    public async ValueTask<UrlAnalysisOutcome> Handle(AnalyzeUrlCommand command, CancellationToken cancellationToken)
    {
        return await gateway.AnalyzeUrlAsync(command.Url.Trim(), cancellationToken);
    }
}
