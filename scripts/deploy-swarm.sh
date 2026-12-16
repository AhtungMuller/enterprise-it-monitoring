#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Инициализация кластера Docker Swarm ==="
if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init --advertise-addr 127.0.0.1
else
  echo "Docker Swarm уже активен."
fi

echo "=== 2. Запуск локального Docker Registry (localhost:5000) ==="
if ! docker ps --format '{{.Names}}' | grep -q '^registry$'; then
  docker rm -f registry >/dev/null 2>&1 || true
  docker run -d -p 5000:5000 --restart=always --name registry registry:2
else
  echo "Локальный registry уже запущен."
fi

echo "=== 3. Сборка и публикация всех 7 образов в локальный Registry ==="
SERVICES="postgres cmdb-api proxy node-exporter prometheus alertmanager grafana"
for svc in $SERVICES; do
  echo "--> Сборка monitoring-${svc}..."
  docker build -t "localhost:5000/monitoring-${svc}:latest" "./${svc}"
  docker push "localhost:5000/monitoring-${svc}:latest"
done

echo "=== 4. Развёртывание стека monitoring в кластере Docker Swarm ==="
docker stack deploy -c docker-stack.yaml monitoring

echo "=== 5. Статус сервисов кластера ==="
sleep 5
docker stack services monitoring
echo ""
echo "Готово! Веб-портал доступен по адресу: http://localhost"
echo "Grafana: http://localhost:3000 | Prometheus: http://localhost:9090 | Alertmanager: http://localhost:9093"
