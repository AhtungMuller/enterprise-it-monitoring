$ErrorActionPreference = "Stop"

Write-Host "=== 1. Инициализация кластера Docker Swarm ===" -ForegroundColor Cyan
$swarmState = docker info --format '{{.Swarm.LocalNodeState}}'
if ($swarmState -ne "active") {
    docker swarm init --advertise-addr 127.0.0.1
} else {
    Write-Host "Docker Swarm уже активен."
}

Write-Host "=== 2. Запуск локального Docker Registry (localhost:5000) ===" -ForegroundColor Cyan
$regRunning = docker ps --format '{{.Names}}' | Select-String -Pattern '^registry$'
if (-not $regRunning) {
    docker rm -f registry 2>$null | Out-Null
    docker run -d -p 5000:5000 --restart=always --name registry registry:2
} else {
    Write-Host "Локальный registry уже запущен."
}

Write-Host "=== 3. Сборка и публикация всех 7 образов в локальный Registry ===" -ForegroundColor Cyan
$services = @("postgres", "cmdb-api", "proxy", "node-exporter", "prometheus", "alertmanager", "grafana")
foreach ($svc in $services) {
    Write-Host "--> Сборка monitoring-$svc..."
    docker build -t "localhost:5000/monitoring-${svc}:latest" "./$svc"
    docker push "localhost:5000/monitoring-${svc}:latest"
}

Write-Host "=== 4. Развёртывание стека monitoring в кластере Docker Swarm ===" -ForegroundColor Cyan
docker stack deploy -c docker-stack.yaml monitoring

Write-Host "=== 5. Статус сервисов кластера ===" -ForegroundColor Green
Start-Sleep -Seconds 5
docker stack services monitoring
Write-Host ""
Write-Host "Веб-портал: http://localhost | Grafana: http://localhost:3000 | Prometheus: http://localhost:9090 | Alertmanager: http://localhost:9093"
