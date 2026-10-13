using System.Globalization;
using System.Text;

namespace Prizma.Web.Components.Ui;

/// <summary>Побудова CSV (крапка з комою — роздільник, який Excel з українською локаллю відкриває без налаштувань).</summary>
public sealed class Csv
{
    private readonly StringBuilder _sb = new();

    public Csv Row(params object?[] cells)
    {
        _sb.AppendLine(string.Join(";", cells.Select(Cell)));
        return this;
    }

    private static string Cell(object? v)
    {
        var s = v switch
        {
            null => "",
            double d => d.ToString("0.####", CultureInfo.InvariantCulture),
            DateTime dt => dt.ToString("yyyy-MM-dd HH:mm"),
            _ => v.ToString() ?? "",
        };
        // захист від CSV-ін'єкцій: значення, що починається з = + - @, Excel виконав би як формулу
        if (s.Length > 0 && "=+-@".Contains(s[0])) s = "'" + s;
        return s.IndexOfAny([';', '"', '\n', '\r']) >= 0 ? $"\"{s.Replace("\"", "\"\"")}\"" : s;
    }

    public override string ToString() => _sb.ToString();
}
