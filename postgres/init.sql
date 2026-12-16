-- Инициализация базы данных CMDB и журнала инцидентов IT-инфраструктуры предприятия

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

CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    alert_name VARCHAR(150) NOT NULL,
    severity VARCHAR(30) NOT NULL DEFAULT 'warning',
    status VARCHAR(20) NOT NULL DEFAULT 'firing',
    source VARCHAR(100) NOT NULL DEFAULT 'prometheus',
    description TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS system_state (
    key VARCHAR(64) PRIMARY KEY,
    value VARCHAR(255) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO system_state (key, value)
VALUES ('simulated_cpu_percent', '24.5')
ON CONFLICT (key) DO NOTHING;

INSERT INTO infrastructure_nodes (hostname, ip_address, role, environment, status, cpu_cores, ram_gb) VALUES
('srv-app-01.corp.local', '10.10.1.11', 'Сервер приложений (ERP)', 'production', 'online', 16, 64),
('srv-app-02.corp.local', '10.10.1.12', 'Сервер приложений (CRM)', 'production', 'online', 16, 64),
('srv-db-01.corp.local', '10.10.2.10', 'Основной кластер БД PostgreSQL', 'production', 'online', 32, 128),
('srv-db-02.corp.local', '10.10.2.11', 'Реплика БД PostgreSQL', 'production', 'online', 32, 128),
('srv-gw-01.corp.local', '10.10.0.5', 'Пограничный балансировщик Nginx', 'production', 'online', 8, 16),
('srv-ci-01.corp.local', '10.10.3.20', 'Сервер сборки CI/CD Runner', 'staging', 'online', 8, 32)
ON CONFLICT (hostname) DO NOTHING;

INSERT INTO incidents (alert_name, severity, status, source, description) VALUES
('SystemInitialized', 'info', 'resolved', 'cmdb-api', 'Система мониторинга и управления IT-инфраструктурой успешно инициализирована')
ON CONFLICT DO NOTHING;
