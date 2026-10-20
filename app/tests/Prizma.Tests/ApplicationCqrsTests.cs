using FluentValidation;
using Mediator;
using Microsoft.Extensions.DependencyInjection;
using Prizma.Application;
using Prizma.Application.Analysis;
using Prizma.Application.Corpus;
using Prizma.Application.Sources;
using Prizma.Domain.Analysis;
using Prizma.Domain.Sources;
using Prizma.Infrastructure;

namespace Prizma.Tests;

public sealed class ApplicationCqrsTests
{
    private static ServiceProvider BuildTestServiceProvider()
    {
        var services = new ServiceCollection();
        services.AddPrizmaApplication();
        services.AddPrizmaInfrastructure(appDbPath: "non_existent_test_db.sqlite", modelServiceUrl: "http://127.0.0.1:59999/");
        return services.BuildServiceProvider();
    }

    [Fact]
    public void SqiScore_ValidatesBoundsAndConfidenceInterval()
    {
        var score = new SqiScore(0.85, 0.80, 0.90);
        Assert.Equal(0.85, score.Value);
        Assert.Equal(0.10, score.Width, precision: 5);

        Assert.Throws<ArgumentOutOfRangeException>(() => new SqiScore(1.2, 0.8, 1.0));
        Assert.Throws<ArgumentException>(() => new SqiScore(0.5, 0.6, 0.8));
    }

    [Fact]
    public async Task AnalyzeTextCommand_ReturnsFourLayerAnalysis_ViaMediator()
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        var sample = "Влада знову мовчить, а насправді все давно вирішено. ТЦК хапають людей на вулицях, як людолови, катастрофа неминуча.";
        var outcome = await mediator.Send(new AnalyzeTextCommand(sample));

        Assert.NotNull(outcome.Analysis);
        Assert.Equal("uk", outcome.Analysis.Language);
        Assert.Equal(RiskLevel.High, outcome.Analysis.Risk);
        Assert.NotEmpty(outcome.Analysis.Detected);
        Assert.Contains(outcome.Analysis.Narratives, n => n.Code == "N2");
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("abc")]
    public async Task AnalyzeTextCommand_ThrowsValidationException_WhenTextTooShort(string invalidText)
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        await Assert.ThrowsAsync<ValidationException>(async () =>
            await mediator.Send(new AnalyzeTextCommand(invalidText)));
    }

    [Theory]
    [InlineData("")]
    [InlineData("not-a-url")]
    [InlineData("ftp://example.com/post")]
    public async Task AnalyzeUrlCommand_ThrowsValidationException_WhenUrlInvalid(string invalidUrl)
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        await Assert.ThrowsAsync<ValidationException>(async () =>
            await mediator.Send(new AnalyzeUrlCommand(invalidUrl)));
    }

    [Fact]
    public async Task GetSourcesQuery_FiltersByGroupAndSortsBySqi()
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        var allSources = await mediator.Send(new GetSourcesQuery());
        Assert.True(allSources.Count >= 4);
        Assert.True(allSources[0].Sqi.Value >= allSources[^1].Sqi.Value);

        var imiOnly = await mediator.Send(new GetSourcesQuery(Group: SourceGroup.ImiWhite));
        Assert.NotEmpty(imiOnly);
        Assert.All(imiOnly, s => Assert.Equal(SourceGroup.ImiWhite, s.Source.Group));
    }

    [Fact]
    public async Task CompareSourcesQuery_ComputesSpreadAndValidatesHandleCount()
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        var cmp = await mediator.Send(new CompareSourcesQuery(["suspilnenews", "legitimniy"]));
        Assert.Equal(2, cmp.Sources.Count);
        Assert.Equal("suspilnenews", cmp.HighestSqiSource.Source.Handle);
        Assert.Equal("legitimniy", cmp.LowestSqiSource.Source.Handle);
        Assert.True(cmp.SqiSpread > 0.5);

        await Assert.ThrowsAsync<ValidationException>(async () =>
            await mediator.Send(new CompareSourcesQuery(["suspilnenews"])));
    }

    [Fact]
    public async Task SearchCorpusQuery_FindsMatchingEntitiesAndNews()
    {
        await using var sp = BuildTestServiceProvider();
        await using var scope = sp.CreateAsyncScope();
        var mediator = scope.ServiceProvider.GetRequiredService<IMediator>();

        var result = await mediator.Send(new SearchCorpusQuery("ТЦК"));
        Assert.True(result.TotalHits > 0);
        Assert.NotEmpty(result.Topics);
    }
}
