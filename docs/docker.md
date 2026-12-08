# Docker и хостинг

## Быстрый запуск

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up --build -d
```

Откройте <http://127.0.0.1:8000/>.

Проверка:

```powershell
docker compose ps
docker compose logs -f --tail=50
```

Остановка:

```powershell
docker compose down
```

`docker compose down` **не удаляет** данные: база и загруженные наборы лежат в
именованном volume `winnow-data`.

## Переменные

| Переменная | Зачем |
|---|---|
| `WINNOW_SECRET` | подпись cookie сессии; обязательна, длинная случайная строка |
| `WINNOW_DB_URL` | по умолчанию `sqlite:////data/winnow.db` |
| `WINNOW_DATA` | папка загруженных наборов, по умолчанию `/data` |
| `WINNOW_INVITE_ONLY` | `1` — регистрация по приглашению, `0` — свободная |
| `WINNOW_AI_PROVIDER` | `fake` без внешней модели или провайдер |
| `OPENROUTER_API_KEY` | ключ модели; только на сервере, не во фронтенде |

Для публичного сервера обязательно:

- свой `WINNOW_SECRET`;
- HTTPS через reverse proxy (Caddy/Nginx);
- регулярный backup volume;
- решение по `WINNOW_INVITE_ONLY`;
- при нескольких активных пользователях — PostgreSQL вместо SQLite.

## Где хостить

Контейнер подходит для VPS, Render, Railway, Fly.io и любого Docker-хостинга.
GitHub Pages для этого **не подходит**: Pages не запускает Python/FastAPI.

Минимальный вариант для демо:

```bash
# на сервере с Docker
git clone https://github.com/sashayasov31032003-netizen/winnow.git
cd winnow
cp .env.example .env
# отредактировать WINNOW_SECRET
docker compose up --build -d
```

Затем поставить Caddy/Nginx перед портом 8000 и выпустить HTTPS-сертификат.

## Backup

```bash
docker run --rm -v winnow_winnow-data:/data -v "$PWD:/backup" alpine \
  tar czf /backup/winnow-data-$(date +%F).tar.gz -C /data .
```

Проверяйте восстановление на копии, а не только наличие архива.
