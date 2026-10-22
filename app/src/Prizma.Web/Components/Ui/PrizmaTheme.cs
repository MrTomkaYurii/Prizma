using MudBlazor;

namespace Prizma.Web.Components.Ui;

/// <summary>Чорно-жовта тема ПРИЗМИ. Кольори дублюються CSS-змінними в wwwroot/app.css.</summary>
public static class PrizmaTheme
{
    public const string Yellow = "#FFD400";
    public const string Black = "#0A0A0A";

    private static readonly string[] Body = ["Inter", "system-ui", "sans-serif"];
    private static readonly string[] Display = ["Unbounded", "Inter", "sans-serif"];

    public static readonly MudTheme Theme = new()
    {
        PaletteDark = new PaletteDark
        {
            Primary = Yellow,
            PrimaryContrastText = Black,
            Secondary = "#F5F5F0",
            Background = Black,
            BackgroundGray = "#111111",
            Surface = "#141414",
            DrawerBackground = Black,
            AppbarBackground = "rgba(10,10,10,0.85)",
            AppbarText = "#F5F5F0",
            TextPrimary = "#F5F5F0",
            TextSecondary = "#A1A1A1",
            ActionDefault = "#A1A1A1",
            LinesDefault = "#262626",
            LinesInputs = "#333333",
            Divider = "#262626",
            Warning = Yellow,
            Error = "#FF5A36",
            Success = "#7BD88F",
            Info = "#8AB4F8",
        },
        // Світла тема: жовтий лишається для заливок (кнопки, активні вкладки) з чорним текстом
        PaletteLight = new PaletteLight
        {
            Primary = Yellow,
            PrimaryContrastText = Black,
            Secondary = "#141414",
            Background = "#F7F7F3",
            BackgroundGray = "#EFEFE9",
            Surface = "#FFFFFF",
            DrawerBackground = "#F7F7F3",
            AppbarBackground = "rgba(247,247,243,0.88)",
            AppbarText = "#141414",
            TextPrimary = "#141414",
            TextSecondary = "#5E5E58",
            ActionDefault = "#5E5E58",
            LinesDefault = "#E2E2DA",
            LinesInputs = "#D0D0C6",
            Divider = "#E2E2DA",
            Warning = "#8A6400",
            Error = "#C0391B",
            Success = "#17884A",
            Info = "#2F6BD0",
        },
        Typography = new Typography
        {
            Default = new DefaultTypography { FontFamily = Body, LetterSpacing = "0" },
            H1 = new H1Typography { FontFamily = Display, FontWeight = "800", LetterSpacing = "-0.02em" },
            H2 = new H2Typography { FontFamily = Display, FontWeight = "700", LetterSpacing = "-0.02em" },
            H3 = new H3Typography { FontFamily = Display, FontWeight = "700" },
            H4 = new H4Typography { FontFamily = Display, FontWeight = "700" },
            H5 = new H5Typography { FontFamily = Display, FontWeight = "700" },
            H6 = new H6Typography { FontFamily = Display, FontWeight = "500" },
            Button = new ButtonTypography { FontFamily = Body, FontWeight = "600", TextTransform = "none", LetterSpacing = "0" },
        },
        LayoutProperties = new LayoutProperties { DefaultBorderRadius = "14px" },
    };
}
