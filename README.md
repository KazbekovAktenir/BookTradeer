# BookTrader

BookTrader - Django-приложение для добавления книг, поиска книг и обмена между пользователями.

Проект поддерживает два режима запуска:

- локально без Docker: SQLite + InMemory Channels;
- через Docker Compose: PostgreSQL + Redis + nginx.

## Режимы работы

### Локальный режим

Если переменная `DATABASE_ENGINE` не задана, проект использует SQLite:

```env
DATABASE_ENGINE=sqlite
```

Для WebSocket-слоя Redis локально не нужен. Если `REDIS_URL` не задан, Django Channels использует:

```python
channels.layers.InMemoryChannelLayer
```

Это удобно для обычной разработки на одном процессе.

### Docker-режим

В `docker-compose.yml` для контейнера `web` выставлено:

```yaml
DATABASE_ENGINE: postgres
REDIS_URL: redis://redis:6379/0
```

Поэтому в Docker приложение использует PostgreSQL и Redis.

## Где хранить `.env`

Файл `.env` должен лежать в корне проекта, рядом с `manage.py` и `docker-compose.yml`:

```text
BookTrader/
  .env
  manage.py
  docker-compose.yml
  README.md
```

`.env` не нужно коммитить в Git, он уже добавлен в `.gitignore`.

## `.env` для локального запуска

Минимальный локальный `.env`:

```env
DATABASE_ENGINE=sqlite
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

GOOGLE_BOOKS_API_KEY=
GOOGLE_BOOKS_RATE_LIMIT=8
```

Можно вообще не указывать `DATABASE_ENGINE`: по умолчанию будет SQLite.

Если хотите открыть сайт с другого устройства в локальной сети:

```env
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

Для разработки можно разрешить все хосты:

```env
DJANGO_ALLOWED_HOSTS=*
```

## `.env` для Docker

Минимальный вариант:

```env
POSTGRES_DB=booktrader
POSTGRES_USER=booktrader
POSTGRES_PASSWORD=booktrader_password
POSTGRES_PORT=5432

DJANGO_ALLOWED_HOSTS=*

GOOGLE_BOOKS_API_KEY=
GOOGLE_BOOKS_RATE_LIMIT=8
```

`DATABASE_ENGINE`, `POSTGRES_HOST` и `REDIS_URL` в `.env` для Docker указывать не обязательно: они уже задаются в `docker-compose.yml`.

## Запуск локально без Docker

1. Создайте и активируйте виртуальное окружение.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Если не хотите менять политику навсегда, можно разрешить выполнение только для текущего окна PowerShell:

```powershell
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
.\.venv\Scripts\Activate.ps1
```

После этого закройте и заново откройте PowerShell, затем снова выполните:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Установите зависимости:

```bash
pip install -r requirements
```

3. Создайте локальный `.env` из примера выше.

4. Примените миграции. Будет создан файл `db.sqlite3`:

```bash
python manage.py migrate
```

5. Заполните базовые категории и теги:

```bash
python manage.py setup_book_data
```

6. Создайте администратора:

```bash
python manage.py createsuperuser
```

7. Запустите сервер:

```bash
python manage.py runserver
```

Адрес:

```text
http://127.0.0.1:8000/
```

Админ-панель:

```text
http://127.0.0.1:8000/admin/
```

Если нужно открыть локально запущенный сервер с другого устройства в той же сети, запускайте Django так:

```bash
python manage.py runserver 0.0.0.0:8000
```

`0.0.0.0` означает, что сервер слушает не только `127.0.0.1`, а все сетевые интерфейсы компьютера. После этого с другого устройства можно открыть сайт по IP-адресу компьютера:

```text
http://<IP-адрес-компьютера>:8000/
```

Например:

```text
http://192.168.1.6:8000/
```

Для такого запуска добавьте IP компьютера в `.env`:

```env
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.6
```

Для разработки можно использовать:

```env
DJANGO_ALLOWED_HOSTS=*
```

Важно: если нужна GPS-геолокация на телефоне или другом устройстве, лучше запускать проект через Docker и заходить по HTTPS:

```text
https://192.168.1.6:8443/
```

Браузеры обычно не дают доступ к геолокации на обычном `http://<IP>:8000/`.

## Запуск через Docker Compose

1. Создайте `.env` из Docker-примера выше.

2. Соберите и запустите контейнеры:

```bash
docker compose up -d --build
```

При старте контейнер `web` сам выполняет:

```bash
python manage.py migrate --noinput
python manage.py collectstatic --noinput
```

3. Заполните базовые категории и теги:

```bash
docker compose exec web python manage.py setup_book_data
```

4. Создайте администратора:

```bash
docker compose exec web python manage.py createsuperuser
```

5. Откройте сайт:

```text
http://localhost:8081/
https://localhost:8443/
```

HTTPS использует локальный самоподписанный сертификат, браузер может показать предупреждение.

## GPS и доступ с других устройств

Если вы открываете проект с телефона или другого устройства в локальной сети и хотите, чтобы работала GPS-геолокация, заходите по HTTPS через порт `8443`:

```text
https://<IP-адрес-компьютера>:8443/
```

Например:

```text
https://192.168.1.6:8443/
```

Обычный HTTP на `8081` может открывать сайт, но браузеры часто блокируют геолокацию на небезопасном соединении. Для GPS нужен HTTPS. Так как сертификат локальный и самоподписанный, браузер может показать предупреждение безопасности: для локальной разработки это ожидаемо.

## Полезные команды

Тесты локально:

```bash
python manage.py test webapp.tests
```

Тесты в Docker:

```bash
docker compose exec web python manage.py test webapp.tests
```

Пересобрать только `web`:

```bash
docker compose build web
docker compose up -d web
```

Логи Django:

```bash
docker compose logs -f web
```

## Частые проблемы

### `Invalid HTTP_HOST header`

Добавьте нужный хост или IP в `.env`:

```env
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

И перезапустите приложение.

### Нужно локально использовать PostgreSQL вместо SQLite

Добавьте в `.env`:

```env
DATABASE_ENGINE=postgres
POSTGRES_DB=booktrader
POSTGRES_USER=booktrader
POSTGRES_PASSWORD=booktrader_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

### Нужно локально использовать Redis вместо InMemory

Запустите Redis и добавьте в `.env`:

```env
REDIS_URL=redis://localhost:6379/0
```

Без `REDIS_URL` будет использоваться InMemory-режим.

## Статика и медиа

- Исходные CSS, JS и изображения лежат в `webapp/static/`.
- Пользовательские загрузки лежат в `media/`.
- Собранная статика Django попадает в `staticfiles/`.
