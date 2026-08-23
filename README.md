# UptimePulse

**UptimePulse is a self-hosted infrastructure monitoring service for tracking resource availability, response time, and error rates.**

The service periodically checks registered infrastructure assets, stores monitoring results, and provides a dashboard for analyzing availability and performance.

Built with **Django, PostgreSQL, Nginx, Gunicorn, Docker, and GitHub Actions**.

> Originally developed as a university coursework project focused on designing operational processes for an IT monitoring service.

---

## Features

* 🔐 **Authentication & role-based access control**

  * `Admin` — full access to infrastructure assets
  * `DevOps` — infrastructure management and operational access
  * `Viewer` — read-only access to monitoring data

* 🖥️ **Infrastructure asset management**

  * Create, update, and delete monitored resources
  * Configure monitoring intervals
  * Track resource ownership and current status

* 📡 **Availability monitoring**

  * HTTP health checks
  * HTTP status code tracking
  * Response time measurement
  * Monitoring event history

* 📊 **Monitoring dashboard**

  * Overall uptime
  * Error rate
  * Average response time
  * Total resources and checks
  * Recent monitoring events
  * Per-resource statistics

* 🐳 **Containerized deployment**

  * Docker Compose
  * Nginx reverse proxy
  * Gunicorn application server
  * PostgreSQL database

* ⚙️ **Automation**

  * Django management command for batch monitoring
  * GitHub Actions CI pipeline
  * Automated tests and Docker image builds

* 🔒 **Security**

  * Django password hashing
  * CSRF protection
  * Role-based access control
  * Owner-based object filtering
  * Environment-based secret configuration
  * `HttpOnly` session and CSRF cookies

---

## Architecture

UptimePulse consists of three main services running inside a Docker network:

```text
                    ┌─────────────┐
                    │   Client    │
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │    Nginx    │
                    │Reverse Proxy│
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │   Django    │
                    │   Gunicorn  │
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │ PostgreSQL  │
                    └─────────────┘
```

### Request flow

1. The client sends a request to the Nginx container.
2. Nginx serves static and media files directly.
3. Application requests are proxied to Django/Gunicorn.
4. Django processes the request and interacts with PostgreSQL.
5. The response is returned through Nginx.

---

## Monitoring Architecture

Monitoring checks are performed by a dedicated service layer and can be triggered through the Django management command:

```text
┌──────────────────────┐
│  manage.py scan      │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ Monitoring Service   │
└──────────┬───────────┘
           │
           │ HTTP checks
           ▼
   ┌───────┼────────┐
   ▼       ▼        ▼
Service A Service B Service C
   │       │        │
   └───────┼────────┘
           ▼
     PostgreSQL
```

Only active assets (`is_active=True`) are included in monitoring runs.

For every check, UptimePulse records:

* check success or failure;
* HTTP response status;
* response time in milliseconds;
* event timestamp.

Run a monitoring scan with:

```bash
python manage.py scan
```

---

## Dashboard

The dashboard provides an overview of the current monitoring state.

Tracked metrics include:

| Metric                    | Description                           |
| ------------------------- | ------------------------------------- |
| **Uptime**                | Percentage of successful checks       |
| **Error Rate**            | Percentage of failed checks           |
| **Average Response Time** | Mean HTTP response time               |
| **Total Resources**       | Number of registered assets           |
| **Total Checks**          | Number of performed monitoring checks |
| **Recent Events**         | Latest monitoring results             |

---

## Role-Based Access Control

UptimePulse uses three application roles:

### Admin

Full access to infrastructure assets and monitoring data.

### DevOps

Can manage infrastructure assets and perform operational tasks.

### Viewer

Read-only access to dashboards and monitoring information.

Access restrictions are implemented at the application layer using a reusable `role_required` decorator.

---

## Project Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── nginx/
│   └── default.conf
│
├── monitoring/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── services.py
│   ├── permissions.py
│   ├── tests.py
│   └── management/
│       └── commands/
│           └── scan.py
│
├── templates/
│
├── uptimepulse/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
│
├── Dockerfile
├── docker-compose.yml
├── manage.py
└── requirements.txt
```

---

## Tech Stack

**Backend**

* Python
* Django
* Gunicorn

**Database**

* PostgreSQL

**Infrastructure**

* Docker
* Docker Compose
* Nginx

**Testing & CI**

* Django Test Framework
* GitHub Actions

---

## Quick Start

### Prerequisites

* Docker
* Docker Compose

No local Python or PostgreSQL installation is required.

### macOS / Linux

```bash
cp .env.example .env

docker compose up --build -d

docker compose exec app python manage.py createsuperuser

docker compose exec app python manage.py scan
```

### Windows PowerShell

```powershell
Copy-Item .env.example .env

docker compose up --build -d

docker compose exec app python manage.py createsuperuser

docker compose exec app python manage.py scan
```

The application will be available at:

```text
http://localhost:8001
```

Health endpoint:

```text
http://localhost:8001/health/
```

---

## Operational Commands

### Run monitoring

```bash
docker compose exec app python manage.py scan
```

### Run tests

```bash
docker compose exec app python manage.py test
```

### View logs

```bash
docker compose logs -f app web db
```

### Stop services

```bash
docker compose down
```

### Remove services and volumes

```bash
docker compose down -v
```

---

## CI Pipeline

UptimePulse uses **GitHub Actions** for continuous integration.

The CI pipeline performs the following steps:

1. Sets up Python 3.11.
2. Installs project dependencies.
3. Applies database migrations.
4. Runs the Django test suite.
5. Builds the Docker image.

This ensures that changes are automatically tested and the application remains buildable.

---

## Testing

The test suite covers core application functionality, including:

* role-based access restrictions;
* CRUD permissions for different roles;
* infrastructure asset ownership;
* uptime calculation;
* error-rate calculation;
* average response-time calculation;
* health endpoint availability.

Run the complete test suite with:

```bash
docker compose exec app python manage.py test
```

---

## Configuration

Configuration is provided through environment variables.

Example `.env`:

```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_DB=uptimepulse
POSTGRES_USER=uptimepulse
POSTGRES_PASSWORD=your-password
```

For CI, the application can use SQLite:

```env
USE_SQLITE=1
```

This allows tests to run without requiring a PostgreSQL service.

---

## Security

UptimePulse includes several application-level security measures:

* password hashing through Django's authentication system;
* CSRF protection;
* role-based access control;
* owner-based object filtering;
* secrets supplied through environment variables;
* `HttpOnly` session and CSRF cookies.

Production deployments should additionally configure HTTPS, secure cookies, restricted allowed hosts, and production-grade secret management.

---

## Project Goals

The project was designed to explore practical aspects of building and operating a containerized web service, including:

* backend application architecture;
* infrastructure monitoring;
* authentication and authorization;
* relational data modeling;
* containerized deployment;
* reverse proxy configuration;
* automated testing;
* continuous integration.

---

## License

This project is intended for educational and portfolio purposes.
