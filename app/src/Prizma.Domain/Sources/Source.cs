namespace Prizma.Domain.Sources;

/// <summary>Зовнішній еталон, до якого належить джерело. ПРИЗМА їх не присвоює — лише показує.</summary>
public enum SourceGroup
{
    /// <summary>Немає в жодному еталонному переліку.</summary>
    Unlabeled,
    /// <summary>Білий список ІМІ.</summary>
    ImiWhite,
    /// <summary>Переліки СБУ / РНБО.</summary>
    OfficialList,
}

public enum SourceKind { TelegramChannel, Website }

/// <summary>Джерело новин: Telegram-канал або онлайн-видання.</summary>
public sealed record Source(string Handle, string Title, SourceKind Kind, SourceGroup Group);
