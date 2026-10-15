namespace Prizma.Web.Demo;

public enum UserRole { Reader, Moderator }

/// <summary>
/// ЧЕРНЕТКА персонального кабінету: вхід, профіль, підписки, власні джерела, налаштування. Живе в пам'яті сеансу.
/// У робочій версії — акаунт користувача в БД (спосіб входу ще не обрано).
/// </summary>
public sealed class DraftUser
{
    private readonly DraftSourceQueue queue;

    /// <summary>Що зберігається локально (без ключа ШІ — лише його останні 4 символи).</summary>
    public sealed record Profile(bool SignedIn, string Name, string Email, string Bio, string? Avatar, List<string> Followed,
        int TopicsOnHome, List<string> AlertKinds, bool AiEnabled, string AiProvider, string? AiKeyTail, decimal AiLimit, decimal AiSpent);

    public DraftUser(DraftSourceQueue queue, DraftData data)
    {
        this.queue = queue;
        if (!data.IsReal) return;
        Id = "local";               // поки один локальний користувач (акаунти — під час розгортання)
        Followed.Clear();
        Email = "";
        Name = "Читач";
        if (LocalStore.Load<Profile?>("profile", () => null) is { } p)
        {
            (SignedIn, Name, Email, Bio, AvatarDataUrl, TopicsOnHome) = (p.SignedIn, p.Name, p.Email, p.Bio, p.Avatar, p.TopicsOnHome);
            Followed.UnionWith(p.Followed);
            AlertKinds.Clear(); AlertKinds.UnionWith(p.AlertKinds);
            (AiEnabled, AiProvider, AiKeyTail, AiMonthlyLimitUsd, AiSpentUsd) = (p.AiEnabled, p.AiProvider, p.AiKeyTail, p.AiLimit, p.AiSpent);
        }
        Changed += () => LocalStore.Save("profile", new Profile(SignedIn, Name, Email, Bio, AvatarDataUrl, Followed.ToList(),
            TopicsOnHome, AlertKinds.ToList(), AiEnabled, AiProvider, AiKeyTail, AiMonthlyLimitUsd, AiSpentUsd));
    }

    public const long MaxAvatarBytes = 1_000_000;
    public const int MinTopicsOnHome = 5, MaxTopicsOnHome = 11;

    /// <summary>Ідентифікатор сеансу — у робочій версії ідентифікатор акаунта.</summary>
    public string Id { get; private set; } = Guid.NewGuid().ToString("N");
    public bool SignedIn { get; private set; } = true;
    public UserRole Role { get; private set; } = UserRole.Moderator; // чернетка: щоб було видно адмінку
    public string Name { get; private set; } = "Аналітик";
    public string Email { get; private set; } = "analyst@example.com";
    public string Bio { get; private set; } = "";
    public string? AvatarDataUrl { get; private set; }
    public HashSet<string> Followed { get; } = ["novyny_247", "insider_z"];

    /// <summary>Скільки тем показувати на головній (налаштування кабінету).</summary>
    public int TopicsOnHome { get; private set; } = MinTopicsOnHome;

    /// <summary>Які сповіщення надсилати.</summary>
    public HashSet<string> AlertKinds { get; } = ["spike", "narrative", "reply", "source"];

    // ---- Платна опція «Пояснення від ШІ»: користувач підключає власний ключ API й ліміт витрат ----
    public static readonly string[] AiProviders = ["OpenAI", "Anthropic (Claude)", "Google (Gemini)"];
    public bool AiEnabled { get; private set; }
    public string AiProvider { get; private set; } = AiProviders[0];
    /// <summary>Лише останні 4 символи ключа — сам ключ у чернетці ніде не зберігається й не надсилається.</summary>
    public string? AiKeyTail { get; private set; }
    public decimal AiMonthlyLimitUsd { get; private set; } = 2m;
    public decimal AiSpentUsd { get; private set; }

    public void ConnectAi(string provider, string key, decimal limit)
    {
        (AiEnabled, AiProvider, AiMonthlyLimitUsd) = (true, provider, Math.Clamp(limit, 0.5m, 100m));
        AiKeyTail = key.Length >= 4 ? key[^4..] : "····";
        Changed?.Invoke();
    }

    public void DisconnectAi() { (AiEnabled, AiKeyTail) = (false, null); Changed?.Invoke(); }

    /// <summary>Списати вартість запиту; false — якщо перевищено місячний ліміт.</summary>
    public bool ChargeAi(decimal usd)
    {
        if (AiSpentUsd + usd > AiMonthlyLimitUsd) return false;
        AiSpentUsd += usd;
        Changed?.Invoke();
        return true;
    }

    public event Action? Changed;

    public IReadOnlyList<CustomSource> CustomSources => queue.Of(Id);

    public string Initials => string.Concat(Name.Split(' ', StringSplitOptions.RemoveEmptyEntries).Take(2).Select(w => char.ToUpperInvariant(w[0])));

    public void SignIn(string name, string email)
    {
        (SignedIn, Name, Email) = (true, string.IsNullOrWhiteSpace(name) ? Name : name.Trim(), email.Trim());
        Changed?.Invoke();
    }

    public void SignOut() { SignedIn = false; Changed?.Invoke(); }

    public void UpdateProfile(string name, string bio)
    {
        Name = string.IsNullOrWhiteSpace(name) ? Name : name.Trim()[..Math.Min(name.Trim().Length, 60)];
        Bio = (bio ?? "").Trim()[..Math.Min((bio ?? "").Trim().Length, 280)];
        Changed?.Invoke();
    }

    public void SetAvatar(string? dataUrl) { AvatarDataUrl = dataUrl; Changed?.Invoke(); }
    public void SetTopicsOnHome(int n) { TopicsOnHome = Math.Clamp(n, MinTopicsOnHome, MaxTopicsOnHome); Changed?.Invoke(); }

    public void ToggleFollow(string handle)
    {
        if (!Followed.Remove(handle)) Followed.Add(handle);
        Changed?.Invoke();
    }

    public void ToggleAlert(string kind)
    {
        if (!AlertKinds.Remove(kind)) AlertKinds.Add(kind);
        Changed?.Invoke();
    }

    /// <summary>Додає власне джерело в спільну чергу: лише t.me/… або http(s)-адреса сайту.</summary>
    public string? AddCustomSource(string address)
    {
        var a = (address ?? "").Trim();
        if (a.StartsWith('@')) a = "https://t.me/" + a[1..];
        if (!Uri.TryCreate(a, UriKind.Absolute, out var u) || (u.Scheme != Uri.UriSchemeHttps && u.Scheme != Uri.UriSchemeHttp))
            return "Вкажіть посилання на канал (https://t.me/назва або @назва) чи адресу сайту.";
        if (queue.Exists(u.ToString())) return "Це джерело вже додано.";
        queue.Add(new(u.ToString(), Id, Name, DateTime.Now, CustomSourceStatus.Queued));
        Changed?.Invoke();
        return null;
    }

    public void RemoveCustomSource(CustomSource s) { if (s.UserId == Id) queue.Remove(s); Changed?.Invoke(); }
}
