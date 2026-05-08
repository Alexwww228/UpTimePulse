# UptimePulse

UptimePulse - кроссплатформенный ИТ-сервис мониторинга доступности ресурсов для курсовой работы:
"Проектирование процессов эксплуатации ИТ-сервиса UptimePulse (мониторинг доступности ресурсов)".

Проект реализован на Django с контейнеризацией через Docker и включает:
- ролевую модель пользователей (Admin, DevOps, Viewer);
- управление инфраструктурными активами (CRUD);
- логирование проверок доступности;
- dashboard с метриками uptime, average response time и error rate;
- management-команду для пакетного мониторинга;
- CI-конвейер GitHub Actions.

## 1. Архитектура

Сервис разворачивается в Docker-сети и состоит из 3 компонентов:
- `web` - Nginx (reverse proxy, раздача static/media);
- `app` - Django + Gunicorn (бизнес-логика и UI);
- `db` - PostgreSQL (хранение данных мониторинга и пользователей).

Сценарий обработки запроса:
1. Клиент обращается к `web` на `localhost:8000`.
2. Nginx отдает `/static` и `/media` напрямую, остальные запросы проксирует в `app`.
3. Django обрабатывает запрос, обращается к PostgreSQL (`db`) и возвращает результат.

## 2. Функциональные возможности

### 2.1 Аутентификация и профили
- Регистрация через пользовательскую форму.
- Вход/выход через стандартные механизмы Django auth.
- Профиль пользователя с аватаром и ролью.

### 2.2 Роли и доступ
- `Admin`: полный доступ к созданию/изменению/удалению ресурсов.
- `DevOps`: доступ к управлению ресурсами и эксплуатационным операциям.
- `Viewer`: только просмотр dashboard и списков.

Ограничения реализованы на уровне view через декоратор `role_required`.

### 2.3 Управление ресурсами
Модель `InfrastructureAsset`:
- название сервиса;
- URL;
- текущий статус (`UP`, `DOWN`, `UNKNOWN`);
- владелец;
- флаг активности;
- интервал проверки;
- время последней проверки.

### 2.4 Мониторинг
Сервис `monitoring/services.py` выполняет HTTP-проверки через `requests`, фиксирует:
- успешность проверки;
- HTTP-код ответа;
- время отклика в миллисекундах;
- timestamp события.

Команда запуска мониторинга:
```bash
python manage.py scan
```

Проверяются только активные ресурсы (`is_active=True`).

### 2.5 Dashboard
Отображает:
- общее число ресурсов;
- общее число проверок;
- `Uptime %`;
- `Error Rate %`;
- среднее время отклика;
- последние события мониторинга;
- агрегированные метрики по каждому ресурсу.

## 3. Структура проекта

```text
.
├── .github/workflows/ci.yml
├── Dockerfile
├── docker-compose.yml
├── nginx/default.conf
├── manage.py
├── requirements.txt
├── uptimepulse/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── monitoring/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── services.py
│   ├── permissions.py
│   ├── tests.py
│   └── management/commands/scan.py
└── templates/
```

## 4. Быстрый старт (Docker only)

### 4.1 macOS (Bash)
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec app python manage.py createsuperuser
docker compose exec app python manage.py scan
docker compose logs -f app web db
```

### 4.2 Windows (PowerShell)
```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec app python manage.py createsuperuser
docker compose exec app python manage.py scan
docker compose logs -f app web db
```

Приложение доступно по адресу:
`http://localhost:8000`

Health endpoint:
`http://localhost:8000/health/`

## 5. Эксплуатационные команды

Запуск разовой проверки:
```bash
docker compose exec app python manage.py scan
```

Запуск тестов:
```bash
docker compose exec app python manage.py test
```

Остановка:
```bash
docker compose down
```

Полная очистка с volumes:
```bash
docker compose down -v
```

## 6. CI/CD

В проекте настроен GitHub Actions workflow `.github/workflows/ci.yml`:
1. Установка Python 3.11.
2. Установка зависимостей.
3. Миграции.
4. Unit-тесты (`manage.py test`).
5. Проверка сборки Docker-образа.

Это обеспечивает контроль качества и готовность к непрерывной поставке.

## 7. Безопасность

Реализованы базовые меры:
- хеширование паролей встроенными средствами Django;
- CSRF-защита форм;
- role-based access control (RBAC);
- фильтрация объектов по владельцу;
- конфигурация секретов через переменные окружения;
- `HttpOnly` для session/csrf cookies.

## 8. Тестирование

Тестовые сценарии включают:
- запрет CRUD для роли Viewer;
- доступ DevOps к созданию ресурсов;
- корректность расчета метрик (`uptime`, `error_rate`, `avg_response`);
- доступность health endpoint.

## 9. Переменные окружения

Пример в `.env.example`:
- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`

Дополнительно для CI:
- `USE_SQLITE=1` (переключение БД на SQLite для быстрых тестов без PostgreSQL).
