namespace Prizma.Web.Components.Ui;

/// <summary>
/// Компоновка плиток тем у сітці з 3 колонок, яка завжди заповнена без дірок.
/// Перша (найактуальніша) тема займає 2 клітинки. Якщо в останньому ряду лишається місце,
/// остання плитка розтягується: залишок 1 клітинка → на весь ряд, залишок 2 → на 2 клітинки.
/// 5, 8, 11 тем — рівна сітка; 6, 9 — остання на весь ряд; 7, 10 — остання на 2 клітинки.
/// </summary>
public static class TopicGrid
{
    public const int Columns = 3;

    public static int Span(int index, int count)
    {
        if (index == 0) return 2;
        if (index != count - 1) return 1;
        var rest = (count + 1) % Columns; // клітинок з урахуванням широкої першої
        return rest switch { 1 => 3, 2 => 2, _ => 1 };
    }
}
