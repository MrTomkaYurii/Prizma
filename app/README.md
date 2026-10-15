# Застосунок ПРИЗМА (.NET 10, Blazor Server + MudBlazor 9)

**Стан (15.10.2026): реальні дані.** Якщо є база `C:\prizma\datapppp_vN.sqlite` (збирає
`research/08_app/export_app_db.py`), сторінки показують 28 реальних каналів і результати власних моделей
(`Infrastructure/AppDb/AppDbReader.cs` → `Web/Demo/RealData.cs`). Без бази — вигадані чернеткові дані (`Demo/*`).
«Аналіз тексту» поки на демо-аналізаторі (потрібен FastAPI з моделями).

## Архітектура (Clean Architecture)
| Проєкт | Роль | Стан |
|---|---|---|
| `src/Prizma.Domain` | сутності: каталог технік і наративів (`Catalog/`), джерело й SQI (`Sources/`), аналіз поста (`Analysis/`) | ✅ |
| `src/Prizma.Application` | сценарії через **Mediator 3 (martinothamar)** — не MediatR (платний); FluentValidation | порожній |
| `src/Prizma.Infrastructure` | доступ до БД і до Python-сервісу моделей (FastAPI) | порожній |
| `src/Prizma.Web` | інтерфейс: `Components/Pages` (сторінки), `Components/Ui` (призма, спектр технік), `Demo/` (чернеткові дані), `wwwroot/` (стилі) | ✅ чернетка |
| `tests/Prizma.Tests` | тести | — |

## Принципи (рішення автора)
- Усе в реальному часі роблять **власні навчені моделі** (Python, `research/`), результати пишуться в БД, застосунок
  читає готове. LLM — лише платна опція користувача (власний ключ API) для пояснень.
- Підсвітка — лише в тексті (span-модель); фото — окремим блоком і лише за ознак маніпуляції.
- Дизайн «призма»: чорний + жовтий #FFD400; 10 технік = 10 кольорів спектра (`Ui/Spectrum.cs`);
  шрифти Unbounded / Inter / JetBrains Mono.

## Сторінки
Теми (головна) · Тема · Новина · Наживо · Джерела · Джерело · Порівняння · Техніки · Наративи · Пошук (Ctrl+K) ·
Аналіз тексту · Кабінет · Вхід · Сповіщення · Модерація · Звіти PDF/CSV · Про проєкт · Конфіденційність · Умови.

## Запуск
```
dotnet run --project src/Prizma.Web        # http://localhost:5093
```
або в Claude Code: `.claude/launch.json` → `prizma-web`. .NET SDK 10.0.401.

## Далі
Application/Infrastructure через Mediator → БД (PostgreSQL / SQLite з `C:\prizma\data\analysis.sqlite`) →
Python FastAPI з моделями (оцінка поста/URL, SQI-E → JSON) → заміна `Demo/*` реальними даними.
Розгортання: захист — десктоп + тунель; постійно — VPS 16 ГБ без GPU або гібрид (моделі вдома, VPS — лише застосунок і БД).
