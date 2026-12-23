# deploy — запуск «ПРИЗМИ» на домашньому ПК

| Навіщо | Як | Адреса сайту |
|---|---|---|
| розробка, локально, з монітором ресурсів | `local/start.cmd` | http://localhost:5093 |
| публічний сайт | пульт `prizma_panel.ps1` | https://prizma-news.pp.ua (порт `:5095`) |

Обидва використовують порт `:8077`, тож запускати варто лише один із них.

## Публічний запуск

Піднімає сервіс моделей (`:8077`), сайт (`:5095`) і тунель Cloudflare (https://prizma-news.pp.ua).

| Файл | Що робить |
|---|---|
| `prizma_panel.ps1` | пульт: стан частин, кнопки «Запустити», «Зупинити», «Перезапустити», «Журнали» |
| `start_prizma_public.ps1` | запускає те, що ще не працює |
| `stop_prizma_public.ps1` | зупиняє тунель, сайт і сервіс моделей |
| `prizma.ico` | значок |

Код сервісу береться з репозиторію, у якому лежить ця тека. Поза git, у `C:\prizma`, залишаються: `.venv`, дані,
моделі, ключі, опублікована збірка сайту `app_public` і журнали `logs`. Також потрібні `dotnet` і `cloudflared`
з налаштованим тунелем `prizma`.

Ярлик пульта (ціль):

```
powershell.exe -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\Prizma-main\deploy\prizma_panel.ps1"
```

Автозапуску при вході у Windows немає. Щоб увімкнути, покладіть у теку `shell:startup` файл `.cmd`, який запускає
`start_prizma_public.ps1`.
