using FluentValidation;
using Mediator;
using Prizma.Application.Abstractions;

namespace Prizma.Application.Analysis;

/// <summary>Команда декомпозиції довільного тексту за 4 шарами картки поста (техніки, фрагменти, мішені, наративи).</summary>
public sealed record AnalyzeTextCommand(string Text) : ICommand<TextAnalysisOutcome>;

public sealed class AnalyzeTextCommandValidator : AbstractValidator<AnalyzeTextCommand>
{
    public const int MinTextLength = 5;
    public const int MaxTextLength = 20_000;

    public AnalyzeTextCommandValidator()
    {
        RuleFor(x => x.Text)
            .Cascade(CascadeMode.Stop)
            .NotEmpty().WithMessage("Текст для аналізу не може бути порожнім.")
            .Must(t => t.Trim().Length >= MinTextLength)
            .WithMessage($"Текст має містити щонайменше {MinTextLength} символів.")
            .MaximumLength(MaxTextLength)
            .WithMessage($"Довжина тексту не може перевищувати {MaxTextLength:N0} символів.");
    }
}

public sealed class AnalyzeTextCommandHandler(ITextAnalysisGateway gateway)
    : ICommandHandler<AnalyzeTextCommand, TextAnalysisOutcome>
{
    public async ValueTask<TextAnalysisOutcome> Handle(AnalyzeTextCommand command, CancellationToken cancellationToken)
    {
        var normalized = command.Text.Trim();
        return await gateway.AnalyzeTextAsync(normalized, cancellationToken);
    }
}
