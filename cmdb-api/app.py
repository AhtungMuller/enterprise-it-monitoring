import os
import socket
import time
from datetime import datetime, timezone
from flask import Flask, jsonify, request, Response
import psycopg2
from psycopg2.extras import RealDictCursor
import requests
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

app = Flask(__name__)

DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "enterprise_monitoring")
DB_USER = os.getenv("DB_USER", "monitor_admin")
DB_PASSWORD = os.getenv("DB_PASSWORD", "monitor_secret")

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
GRAFANA_URL = os.getenv("GRAFANA_URL", "http://grafana:3000")
ALERTMANAGER_URL = os.getenv("ALERTMANAGER_URL", "http://alertmanager:9093")
NODE_EXPORTER_URL = os.getenv("NODE_EXPORTER_URL", "http://node-exporter:9100")

HOSTNAME = socket.gethostname()

# Реестр метрик Prometheus
registry = CollectorRegistry()
HTTP_REQUESTS_TOTAL = Counter(
    "enterprise_api_http_requests_total",
    "Total HTTP requests handled by CMDB API",
    ["method", "endpoint"],
    registry=registry,
)
NODES_TOTAL = Gauge(
    "enterprise_nodes_total",
    "Total number of registered IT infrastructure nodes",
    registry=registry,
)
NODES_ONLINE = Gauge(
    "enterprise_nodes_online",
    "Number of online IT infrastructure nodes",
    registry=registry,
)
NODES_OFFLINE = Gauge(
    "enterprise_nodes_offline",
    "Number of offline IT infrastructure nodes",
    registry=registry,
)
NODES_MAINTENANCE = Gauge(
    "enterprise_nodes_maintenance",
    "Number of IT infrastructure nodes in maintenance",
    registry=registry,
)
INCIDENTS_FIRING = Gauge(
    "enterprise_incidents_firing",
    "Number of active firing incidents",
    registry=registry,
)
SIMULATED_CPU = Gauge(
    "enterprise_simulated_cpu_percent",
    "Simulated cluster CPU load percentage for testing alerting pipeline",
    registry=registry,
)
TOTAL_CPU_CORES = Gauge(
    "enterprise_infrastructure_cpu_cores_total",
    "Total allocated CPU cores across enterprise servers",
    registry=registry,
)
TOTAL_RAM_GB = Gauge(
    "enterprise_infrastructure_ram_gb_total",
    "Total allocated RAM (GB) across enterprise servers",
    registry=registry,
)


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        cursor_factory=RealDictCursor,
    )


def ensure_schema():
    for _ in range(15):
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS infrastructure_nodes (
                        id SERIAL PRIMARY KEY,
                        hostname VARCHAR(100) NOT NULL UNIQUE,
                        ip_address VARCHAR(45) NOT NULL,
                        role VARCHAR(100) NOT NULL,
                        environment VARCHAR(50) NOT NULL DEFAULT 'production',
                        status VARCHAR(20) NOT NULL DEFAULT 'online',
                        cpu_cores INTEGER NOT NULL DEFAULT 4,
                        ram_gb INTEGER NOT NULL DEFAULT 16,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS incidents (
                        id SERIAL PRIMARY KEY,
                        alert_name VARCHAR(150) NOT NULL,
                        severity VARCHAR(30) NOT NULL DEFAULT 'warning',
                        status VARCHAR(20) NOT NULL DEFAULT 'firing',
                        source VARCHAR(100) NOT NULL DEFAULT 'prometheus',
                        description TEXT NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS system_state (
                        key VARCHAR(64) PRIMARY KEY,
                        value VARCHAR(255) NOT NULL,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cur.execute("""
                    INSERT INTO system_state (key, value)
                    VALUES ('simulated_cpu_percent', '24.5')
                    ON CONFLICT (key) DO NOTHING;
                """)
            conn.commit()
            conn.close()
            return
        except Exception:
            time.sleep(2)


ensure_schema()


@app.before_request
def count_requests():
    if request.path != "/metrics":
        HTTP_REQUESTS_TOTAL.labels(method=request.method, endpoint=request.path).inc()


def check_http_service(url):
    try:
        resp = requests.get(url, timeout=1.5)
        return resp.status_code < 400
    except Exception:
        return False


@app.route("/api/health", methods=["GET"])
def health():
    db_ok = False
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.close()
        db_ok = True
    except Exception:
        db_ok = False

    services = {
        "postgres": db_ok,
        "prometheus": check_http_service(f"{PROMETHEUS_URL}/-/healthy"),
        "grafana": check_http_service(f"{GRAFANA_URL}/api/health"),
        "alertmanager": check_http_service(f"{ALERTMANAGER_URL}/-/healthy"),
        "node_exporter": check_http_service(f"{NODE_EXPORTER_URL}/metrics"),
    }

    overall = "healthy" if db_ok else "degraded"
    return jsonify({
        "status": overall,
        "replica_host": HOSTNAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": services,
    }), (200 if db_ok else 503)


@app.route("/api/nodes", methods=["GET"])
def list_nodes():
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM infrastructure_nodes ORDER BY id ASC")
        rows = cur.fetchall()
    conn.close()
    for r in rows:
        r["updated_at"] = r["updated_at"].isoformat()
    return jsonify({"replica_host": HOSTNAME, "nodes": rows})


@app.route("/api/nodes", methods=["POST"])
def create_node():
    data = request.get_json(force=True)
    hostname = data.get("hostname", "").strip()
    ip_address = data.get("ip_address", "").strip()
    role = data.get("role", "").strip()
    environment = data.get("environment", "production").strip()
    status = data.get("status", "online").strip()
    cpu_cores = int(data.get("cpu_cores", 4))
    ram_gb = int(data.get("ram_gb", 16))

    if not hostname or not ip_address or not role:
        return jsonify({"error": "Поля hostname, ip_address и role обязательны"}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO infrastructure_nodes
                    (hostname, ip_address, role, environment, status, cpu_cores, ram_gb)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (hostname, ip_address, role, environment, status, cpu_cores, ram_gb),
            )
            node = cur.fetchone()
        conn.commit()
        node["updated_at"] = node["updated_at"].isoformat()
        return jsonify(node), 201
    except psycopg2.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Узел с таким hostname уже существует"}), 409
    finally:
        conn.close()


@app.route("/api/nodes/<int:node_id>/status", methods=["PATCH"])
def update_node_status(node_id):
    data = request.get_json(force=True)
    new_status = data.get("status", "").strip()
    if new_status not in ("online", "offline", "maintenance"):
        return jsonify({"error": "Допустимые статусы: online, offline, maintenance"}), 400

    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE infrastructure_nodes
            SET status = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            RETURNING *
            """,
            (new_status, node_id),
        )
        node = cur.fetchone()
    conn.commit()
    conn.close()

    if not node:
        return jsonify({"error": "Узел не найден"}), 404

    node["updated_at"] = node["updated_at"].isoformat()
    return jsonify(node)


@app.route("/api/nodes/<int:node_id>", methods=["DELETE"])
def delete_node(node_id):
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM infrastructure_nodes WHERE id = %s RETURNING id", (node_id,))
        deleted = cur.fetchone()
    conn.commit()
    conn.close()
    if not deleted:
        return jsonify({"error": "Узел не найден"}), 404
    return jsonify({"deleted_id": node_id})


@app.route("/api/incidents", methods=["GET"])
def list_incidents():
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT 30")
        rows = cur.fetchall()
    conn.close()
    for r in rows:
        r["created_at"] = r["created_at"].isoformat()
    return jsonify({"incidents": rows})


@app.route("/api/alerts/webhook", methods=["POST"])
def alertmanager_webhook():
    payload = request.get_json(silent=True) or {}
    alerts = payload.get("alerts", [])
    inserted = 0

    conn = get_db_connection()
    with conn.cursor() as cur:
        for alert in alerts:
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            alert_name = labels.get("alertname", "UnknownAlert")
            severity = labels.get("severity", "warning")
            status = alert.get("status", "firing")
            description = (
                annotations.get("description")
                or annotations.get("summary")
                or f"Событие оповещения {alert_name} ({status})"
            )
            cur.execute(
                """
                INSERT INTO incidents (alert_name, severity, status, source, description)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (alert_name, severity, status, "alertmanager", description),
            )
            inserted += 1
    conn.commit()
    conn.close()
    return jsonify({"received": inserted}), 200


@app.route("/api/simulate-load", methods=["GET", "POST"])
def simulate_load():
    conn = get_db_connection()
    if request.method == "POST":
        data = request.get_json(force=True)
        cpu_val = float(data.get("cpu_percent", 25.0))
        cpu_val = max(5.0, min(100.0, cpu_val))
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO system_state (key, value, updated_at)
                VALUES ('simulated_cpu_percent', %s, CURRENT_TIMESTAMP)
                ON CONFLICT (key) DO UPDATE
                SET value = EXCLUDED.value, updated_at = CURRENT_TIMESTAMP
                """,
                (str(round(cpu_val, 1)),),
            )
        conn.commit()
        conn.close()
        return jsonify({"simulated_cpu_percent": round(cpu_val, 1)})

    with conn.cursor() as cur:
        cur.execute("SELECT value FROM system_state WHERE key = 'simulated_cpu_percent'")
        row = cur.fetchone()
    conn.close()
    val = float(row["value"]) if row else 24.5
    return jsonify({"simulated_cpu_percent": val})


@app.route("/metrics", methods=["GET"])
def metrics():
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, COUNT(*) AS cnt, COALESCE(SUM(cpu_cores),0) AS cores, "
                "COALESCE(SUM(ram_gb),0) AS ram FROM infrastructure_nodes GROUP BY status"
            )
            rows = cur.fetchall()

            total = online = offline = maint = 0
            cores = ram = 0
            for r in rows:
                cnt = int(r["cnt"])
                total += cnt
                cores += int(r["cores"])
                ram += int(r["ram"])
                if r["status"] == "online":
                    online = cnt
                elif r["status"] == "offline":
                    offline = cnt
                elif r["status"] == "maintenance":
                    maint = cnt

            NODES_TOTAL.set(total)
            NODES_ONLINE.set(online)
            NODES_OFFLINE.set(offline)
            NODES_MAINTENANCE.set(maint)
            TOTAL_CPU_CORES.set(cores)
            TOTAL_RAM_GB.set(ram)

            cur.execute("SELECT COUNT(*) AS cnt FROM incidents WHERE status = 'firing'")
            inc_row = cur.fetchone()
            INCIDENTS_FIRING.set(int(inc_row["cnt"]) if inc_row else 0)

            cur.execute("SELECT value FROM system_state WHERE key = 'simulated_cpu_percent'")
            cpu_row = cur.fetchone()
            SIMULATED_CPU.set(float(cpu_row["value"]) if cpu_row else 24.5)
        conn.close()
    except Exception:
        pass

    return Response(generate_latest(registry), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
