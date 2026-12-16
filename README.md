# Система мониторинга и управления IT-инфраструктурой крупного предприятия

Практическая часть курсовой работы по дисциплине «Настройка и администрирование сервисного программного обеспечения» (РТУ МИРЭА, кафедра ИИППО).

## Архитектура решения (7 контейнеров)

1. **proxy** (`nginx:alpine`) — единая точка входа (порт `80`), отдаёт веб-портал управления IT-инфраструктурой и проксирует API-запросы (`/api/`, `/metrics`) к кластеру `cmdb-api`.
2. **cmdb-api** (`python:3.12-slim`) — REST API управления реестром серверов (CMDB), журналом инцидентов, эмуляцией нагрузки, приёмом webhook-оповещений от Alertmanager и экспортом метрик Prometheus (`/metrics`).
3. **postgres** (`postgres:16-alpine`) — реляционная СУБД для хранения инвентарной базы серверов (`infrastructure_nodes`), журнала инцидентов (`incidents`) и состояния кластера (`system_state`).
4. **prometheus** (`prom/prometheus:latest`) — сбор, хранение временных рядов (TSDB) и вычисление правил оповещения (`alert_rules.yml`).
5. **alertmanager** (`prom/alertmanager:latest`) — группировка, дедупликация и маршрутизация алертов в `cmdb-api` по webhook.
6. **grafana** (`grafana/grafana:latest`) — автоматическая визуализация метрик (предварительно настроен источник данных Prometheus и дашборд «Мониторинг IT-инфраструктуры предприятия»).
7. **node-exporter** (`prom/node-exporter:latest`) — агент сбора аппаратных и системных метрик ОС.

## Сетевое взаимодействие

Трафик разделён на две изолированные сети:
- `frontend_net` — потребительский трафик (`proxy`, `cmdb-api`, `grafana`).
- `monitoring_net` — технический трафик мониторинга и БД (`postgres`, `cmdb-api`, `prometheus`, `alertmanager`, `node-exporter`, `grafana`).

## Способ 1: Быстрый запуск через Docker Compose

```bash
docker compose up -d --build
```

Проверка работы:
- Веб-портал управления IT-инфраструктурой: http://localhost
- Grafana (логин/пароль `admin` / `admin`): http://localhost:3000
- Prometheus (Targets / Alerts): http://localhost:9090
- Alertmanager: http://localhost:9093
- Node Exporter: http://localhost:9100/metrics

Остановка:
```bash
docker compose down -v
```

## Способ 2: Развёртывание кластера Docker Swarm

В PowerShell (Windows):
```powershell
.\scripts\deploy-swarm.ps1
```

Или в Linux / WSL Ubuntu / Git Bash:
```bash
chmod +x scripts/deploy-swarm.sh
./scripts/deploy-swarm.sh
```

Проверка сервисов и реплик кластера:
```bash
docker stack services monitoring
docker stack ps monitoring
```

Удаление стека Swarm:
```bash
docker stack rm monitoring
```

## Способ 3: CI/CD (GitHub Actions)

1. Создайте репозиторий на GitHub и загрузите проект в ветку `main`.
2. В настройках репозитория (`Settings -> Secrets and variables -> Actions`) добавьте секреты:
   - `DOCKER_USERNAME` — логин Docker Hub
   - `DOCKER_PASSWORD` — пароль или Access Token Docker Hub
3. Выполните `git push origin main` — конвейер `.github/workflows/deploy.yml` автоматически соберёт все 7 образов, опубликует их в Docker Hub, развернёт стенд и проведёт интеграционные тесты.
