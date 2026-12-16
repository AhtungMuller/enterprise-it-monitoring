async function loadHealth() {
    try {
        const res = await fetch('/api/health');
        const data = await res.json();
        const badge = document.getElementById('cluster-status');
        badge.textContent = data.status === 'healthy' ? 'Работает штатно' : 'Деградация сервисов';
        badge.className = 'badge ' + (data.status === 'healthy' ? 'badge-ok' : 'badge-err');
        document.getElementById('replica-host').textContent = data.replica_host || '—';

        const names = {
            postgres: 'СУБД PostgreSQL (CMDB)',
            prometheus: 'Prometheus (TSDB)',
            grafana: 'Grafana (Визуализация)',
            alertmanager: 'Alertmanager (Алерты)',
            node_exporter: 'Node Exporter (Метрики ОС)'
        };

        const cards = document.getElementById('service-cards');
        cards.innerHTML = Object.entries(names).map(([key, label]) => {
            const ok = data.services && data.services[key];
            return `
                <div class="card">
                    <div class="card-title">${label}</div>
                    <div class="card-status ${ok ? 'ok' : 'err'}">
                        ${ok ? '● Доступен' : '● Недоступен'}
                    </div>
                </div>
            `;
        }).join('');
    } catch (e) {
        document.getElementById('cluster-status').textContent = 'Ошибка API';
    }
}

async function loadCpuState() {
    try {
        const res = await fetch('/api/simulate-load');
        const data = await res.json();
        const el = document.getElementById('sim-cpu-value');
        el.textContent = data.simulated_cpu_percent + '%';
        el.style.color = data.simulated_cpu_percent > 80 ? '#f87171' : '#38bdf8';
    } catch (e) {}
}

async function setCpuLoad(val) {
    await fetch('/api/simulate-load', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({cpu_percent: val})
    });
    await loadCpuState();
}

function statusBadge(status) {
    if (status === 'online' || status === 'resolved') return '<span class="badge badge-ok">' + status + '</span>';
    if (status === 'offline' || status === 'firing') return '<span class="badge badge-err">' + status + '</span>';
    return '<span class="badge badge-warn">' + status + '</span>';
}

function severityBadge(sev) {
    if (sev === 'critical') return '<span class="badge badge-err">critical</span>';
    if (sev === 'warning') return '<span class="badge badge-warn">warning</span>';
    return '<span class="badge badge-info">' + sev + '</span>';
}

async function loadNodes() {
    const res = await fetch('/api/nodes');
    const data = await res.json();
    const tbody = document.getElementById('nodes-tbody');
    tbody.innerHTML = (data.nodes || []).map(n => `
        <tr>
            <td>${n.id}</td>
            <td><strong>${n.hostname}</strong></td>
            <td><code>${n.ip_address}</code></td>
            <td>${n.role}</td>
            <td>${n.environment}</td>
            <td>${n.cpu_cores} vCPU / ${n.ram_gb} ГБ</td>
            <td>${statusBadge(n.status)}</td>
            <td>
                <button class="btn btn-sm btn-ok" onclick="changeStatus(${n.id}, 'online')">On</button>
                <button class="btn btn-sm btn-warn" onclick="changeStatus(${n.id}, 'maintenance')">Maint</button>
                <button class="btn btn-sm btn-danger" onclick="changeStatus(${n.id}, 'offline')">Off</button>
                <button class="btn btn-sm btn-secondary" onclick="deleteNode(${n.id})">✕</button>
            </td>
        </tr>
    `).join('');
}

async function loadIncidents() {
    const res = await fetch('/api/incidents');
    const data = await res.json();
    const tbody = document.getElementById('incidents-tbody');
    tbody.innerHTML = (data.incidents || []).map(i => `
        <tr>
            <td>${(i.created_at || '').replace('T', ' ').slice(0, 19)}</td>
            <td><strong>${i.alert_name}</strong></td>
            <td>${severityBadge(i.severity)}</td>
            <td>${statusBadge(i.status)}</td>
            <td><code>${i.source}</code></td>
            <td>${i.description}</td>
        </tr>
    `).join('');
}

async function changeStatus(id, status) {
    await fetch(`/api/nodes/${id}/status`, {
        method: 'PATCH',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({status})
    });
    await loadNodes();
}

async function deleteNode(id) {
    await fetch(`/api/nodes/${id}`, {method: 'DELETE'});
    await loadNodes();
}

function toggleForm() {
    document.getElementById('add-node-form').classList.toggle('hidden');
}

async function addNode(event) {
    event.preventDefault();
    const payload = {
        hostname: document.getElementById('hostname').value,
        ip_address: document.getElementById('ip_address').value,
        role: document.getElementById('role').value,
        environment: document.getElementById('environment').value,
        cpu_cores: parseInt(document.getElementById('cpu_cores').value, 10),
        ram_gb: parseInt(document.getElementById('ram_gb').value, 10)
    };
    const res = await fetch('/api/nodes', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
    });
    if (res.ok) {
        document.getElementById('add-node-form').reset();
        toggleForm();
        await loadNodes();
    } else {
        const err = await res.json();
        alert(err.error || 'Ошибка при добавлении узла');
    }
}

async function refreshAll() {
    await Promise.all([loadHealth(), loadCpuState(), loadNodes(), loadIncidents()]);
}

refreshAll();
setInterval(refreshAll, 10000);
