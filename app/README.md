# Застосунок ПРИЗМА (.NET 10, Blazor Server + MudBlazor 9)

**Стан (19.10.2026): реальні дані + повна Clean Architecture / CQRS.** Якщо є база `C:\prizma\data\app\app_vN.sqlite` (збирає
`research/08_app/export_app_db.py`), сторінки показують 28 реальних каналів, граф каскадного поширення сюжетів (`research/09_diffusion_graph/`) і результати власних моделей (`Prizma.Application` → `Prizma.Infrastructure`).

## Архітектура (Clean Architecture)
| Проєкт | Роль | Стан |
|---|---|---|
| `src/Prizma.Domain` | сутності: каталог технік і наративів (`Catalog/`), джерело й SQI (`Sources/`), аналіз поста (`Analysis/`) | ✅ |
| `src/Prizma.Application` | CQRS-сценарії через **Mediator 3 (martinothamar)**: `AnalyzeTextCommand`, `AnalyzeUrlCommand`, `GetSourcesQuery`, `CompareSourcesQuery`, `SearchCorpusQuery`, конвеєр `ValidationBehavior` (`FluentValidation`), абстракції `ICorpusRepository` та `ITextAnalysisGateway` | ✅ |
| `src/Prizma.Infrastructure` | реалізація репозиторію `SqliteCorpusRepository` (`AppDb/AppDbReader.cs`) та шлюзу моделей `ModelAnalysisGateway` (`ModelService/ModelServiceClient.cs`, `PostAnalysisMapper.cs`) | ✅ |
| `src/Prizma.Web` | інтерфейс: `Components/Pages` (20 адаптивних сторінок, включно з `/graph` та `/graph/{Id}`), `Components/Ui` (призма, спектр технік), `wwwroot/` (стилі) | ✅ |
| `tests/Prizma.Tests` | модульні тести домену, конвеєра Mediator 3 та валідаторів FluentValidation (`ApplicationCqrsTests.cs`) | ✅ |

## Два режими інтерфейсу (20.10.2026)
Перемикач у шапці «Простий / Аналітик» (`Demo/UiMode.cs`; `?mode=`, запам'ятовується; за замовчуванням — простий):
- **Простий** — для пересічного відвідувача: надійність 0–100 словом («висока / середня / низька») і точністю
  («оцінка точна / приблизна / замало даних»), висновок одним реченням («Коротко: …»), людські назви
  («Однобокість», «Пише першим»), список знайдених прийомів замість 10 ймовірностей; «Граф» прихований у меню.
- **Аналітик** — додатково: 90 % інтервали, сирий SQI, k3, частка рос. мови, t₀ / Δt, ймовірності всіх технік,
  позиція в каскаді, граф.
Пояснення для нових відвідувачів: на кожній сторінці `PageIntro` («що тут показано» + згорнуте «Як читати»),
біля термінів і чисел — `InfoTip` «?» (що означає, чого **не** означає, деталь для аналітика), на головній —
`WelcomeBanner` для першого візиту. Усі тексти — в одному місці: `Components/Ui/Help.cs`.
Блоки лише для аналітика — компонент `ForAnalyst` (з `Else` для простого режиму). Іконка вкладки — `wwwroot/favicon.svg`.

## Принципи (рішення автора)
- Усе в реальному часі роблять **власні навчені моделі** (Python, `research/`), результати пишуться в БД, застосунок
  читає готове. LLM — лише платна опція користувача (власний ключ API) для пояснень.
- Підсвітка — лише в тексті (span-модель); фото — окремим блоком і лише за ознак маніпуляції.
- Дизайн «призма»: чорний + жовтий #FFD400; 10 технік = 10 кольорів спектра (`Ui/Spectrum.cs`);
  шрифти Unbounded / Inter / JetBrains Mono.

## Сторінки
Теми (головна) · Тема · Хроніка теми · Граф поширення (`/graph`) · Дерево каскаду (`/graph/{Id}`) · Новина (пост або стаття сайту, блок «Перевірка фактів») · Наживо · Джерела (фільтр «Telegram / Сайти») · Джерело · Порівняння · Техніки · Наративи · Політики · **Спростування** (`/refutations`) · Пошук (Ctrl+K) · Аналіз тексту · Кабінет · Вхід · Сповіщення · Модерація · Про проєкт.

Онлайн-видання й спростування — з бази `app_v4+` (`research/08_app/export_web_factcheck.py`); статті тримаються окремо
від постів Telegram і не входять у загальну статистику, доки не перевірено перенесення моделей на статті.

## Запуск та тестування
```powershell
dotnet test app/Prizma.slnx                        # модульні тести Clean Architecture / CQRS
dotnet run --project app/src/Prizma.Web            # http://localhost:5093
```
