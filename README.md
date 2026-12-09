# Lightweight Container Orchestrator with Automated Deployment Using Ansible and Service Monitoring Using Nagios

A Docker container orchestration and DevOps dashboard built with Docker Engine, FastAPI, SQLite, Ansible, Nagios Core, and React + Vite.

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph Frontend ["Web Dashboard (React + TypeScript + Tailwind)"]
        UI["Real-time Dashboard UI"]
        SSE_CLIENT["SSE & Polling Synchronizer"]
    end

    subgraph Backend ["FastAPI Orchestrator Control Plane"]
        API["REST API Router (/api/*)"]
        SSE_SERVER["Event Stream (/api/system/stream)"]
        DB[(SQLite Database)]
        
        subgraph Services ["Core Orchestrator Engine"]
            DM["DockerManager (Docker SDK)"]
            HM["HealthMonitor (Native + HTTP Probes)"]
            RM["RecoveryManager (State Reconciler & Backoff)"]
            DEP["DeploymentManager (Rolling Updates)"]
            MET["MetricsManager (Real-time Telemetry)"]
            ANS["AnsibleManager (fixed playbooks)"]
            NAG["NagiosManager (status.dat reader)"]
            NREC["NagiosRecoveryManager (explicit allowlist)"]
        end
        
        subgraph Workers ["Autonomous Control Loop"]
            WORKER["Background Monitor Worker (5s interval)"]
        end
    end

    subgraph DockerHost ["Docker Engine (Local Daemon)"]
        ENGINE["Docker Daemon (/var/run/docker.sock or Named Pipe)"]
        CONTAINERS["Managed Application Containers"]
    end

    subgraph DevOps ["DevOps Services"]
        RUNNER["Isolated Ansible runner"]
        NAGIOS["Nagios Core"]
        NSTATUS[(Nagios status.dat)]
    end

    UI -->|HTTP Requests| API
    SSE_CLIENT <-->|Event Stream| SSE_SERVER
    API --> Services
    API --> DB
    WORKER -->|Periodic Health Check| HM
    WORKER -->|Reconcile Desired State| RM
    HM --> DM
    RM --> DM
    RM --> DB
    DEP --> DM
    MET --> DM
    API --> ANS
    ANS -->|Fixed playbooks| RUNNER
    RUNNER -->|Docker Compose| ENGINE
    NAGIOS -->|HTTP checks| API
    NAGIOS --> NSTATUS
    NSTATUS --> NAG
    NAG --> DB
    NAG --> NREC
    NREC --> DM
    DM -->|Docker API| ENGINE
    ENGINE --> CONTAINERS
```

---

## Core Features

1. **Declarative Desired State vs. Actual State**: 
   - Tracks target states (`running`, `stopped`) in SQLite and continually reconciles against actual Docker container lifecycle states.
2. **Autonomous Background Health Monitor**: 
   - Configurable periodic loop (`HEALTH_CHECK_INTERVAL=5`) evaluating both Docker-native container health status and configurable HTTP probe endpoints (`/healthz`, `/`).
3. **Smart Auto-Restart & Crash Loop Prevention**:
   - Immediate automatic recovery for crashed or unhealthy containers with exponential backoff (`RESTART_BACKOFF_BASE * 2^attempts`).
   - Caps restarts at `MAX_RESTART_ATTEMPTS=5` and marks persistent failures as `restart_failed`.
4. **Lifecycle Audit Trail & Event Logging**:
   - Stores chronological transitions: `DEPLOYMENT`, `CONTAINER_STARTED`, `CONTAINER_STOPPED`, `HEALTH_CHECK_FAILED`, `AUTO_RESTART`, `CONTAINER_RECOVERED`, `UPDATE`, and `RESTART_LIMIT_REACHED`.
5. **Real-Time Resource Telemetry**:
   - Real, non-mocked CPU %, Memory usage/limits, Network I/O (RX/TX), and Block I/O directly sampled from Docker Engine stats API.
6. **Live Terminal-Style Log Viewer**:
   - Stream or poll recent stdout/stderr logs with tail selection, auto-refresh, and one-click clipboard copying.
7. **Safe Rolling Updates**:
   - Pulls target images, creates and health-probes temporary verification containers before retiring the old container to minimize downtime and prevent corrupt image rollouts.
8. **Reconciliation on Boot / Process Restart**:
   - On orchestrator restart, loads registered containers from SQLite, inspects live Docker containers, reconciles discrepancies, and resumes monitoring.
9. **Modern Reactive UI**:
   - Tailwind CSS dark-mode dashboard with cluster metric cards, container status badges, port links, modal inspectors, and live SSE updates.
10. **Ansible deployment**:
   - Runs fixed, version-controlled playbooks in an isolated Linux runner; captures status, output, errors, and persistent history.
11. **Nagios Core monitoring**:
   - Checks the FastAPI HTTP endpoint and exposes actual Nagios state, plugin output, alerts, and check history.
12. **Nagios-controlled recovery**:
   - Restarts only containers explicitly mapped to a Nagios service, with a cooldown and hourly attempt limit.
13. **Unified operations dashboard**:
   - Displays deployment history, monitoring data, alerts, recovery outcomes, and existing container metrics.

---

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, Docker SDK for Python (`docker`), Pydantic v2, SQLAlchemy 2.0, SQLite, `httpx`, `uvicorn`.
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Lucide React icons.
- **Testing**: `pytest`, `pytest-asyncio`, FastAPI `TestClient`, and real Docker Engine integration tests.
- **Infrastructure**: Docker Engine, Docker Compose, Ansible Core, Nagios Core, Windows PowerShell support.

---

## Project Structure

```
LightweightOrchestrator/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── containers.py       # Container CRUD, start/stop/restart, logs, stats, update
│   │   │   ├── deployments.py      # Ansible job execution status and history
│   │   │   ├── health.py           # Orchestrator health & Docker connectivity
│   │   │   ├── monitoring.py       # Nagios alerts, checks, and recovery history
│   │   │   └── system.py           # Cluster stats & SSE event streaming
│   │   ├── services/
│   │   │   ├── ansible_manager.py  # Safe execution through the isolated Ansible runner
│   │   │   ├── deployment_manager.py # Rolling updates engine
│   │   │   ├── docker_manager.py     # Docker SDK wrapper with named-pipe support
│   │   │   ├── health_monitor.py     # Native Docker health + HTTP probe checking
│   │   │   ├── nagios_manager.py     # Nagios status-file parsing and history
│   │   │   ├── nagios_recovery_manager.py # Allowlisted restart workflow
│   │   │   ├── metrics_manager.py    # Real Docker CPU/Memory/IO parser
│   │   │   └── recovery_manager.py   # Desired state reconciler & exponential backoff
│   │   ├── workers/
│   │   │   └── monitor.py          # Background async health evaluation worker
│   │   ├── config.py               # Pydantic Settings
│   │   ├── database.py             # SQLite engine and session factory
│   │   ├── main.py                 # FastAPI application and lifespan manager
│   │   ├── models.py               # ContainerModel and EventModel SQLAlchemy tables
│   │   └── schemas.py              # Pydantic request and response schemas
│   ├── tests/
│   │   ├── test_api.py             # FastAPI TestClient API tests
│   │   ├── test_docker_integration.py # Real Docker deploy-kill-recover integration test
│   │   └── test_recovery.py        # Unit tests for backoff and state reconciliation
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ContainerDetailsModal.tsx # Inspector, telemetry, logs, events, update
│   │   │   ├── ContainerTable.tsx        # Container rows with badges & action buttons
│   │   │   ├── DeployModal.tsx           # Container registration modal
│   │   │   ├── Navbar.tsx                # Header with live Docker Engine badge
│   │   │   └── StatsCards.tsx            # Cluster summary cards
│   │   ├── services/
│   │   │   └── api.ts                    # Typed API client
│   │   ├── types/
│   │   │   └── index.ts                  # TypeScript models
│   │   ├── App.tsx                       # Root view with SSE auto-refresh
│   │   ├── index.css                     # Tailwind CSS v4 styling
│   │   └── main.tsx
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docker-compose.yml
├── ansible/
│   ├── inventory.ini
│   ├── requirements.yml
│   └── playbooks/deploy.yml
├── nagios/
│   ├── Dockerfile
│   └── conf.d/orchestrator.cfg
├── pytest.ini
├── run_backend.ps1
├── run_frontend.ps1
├── run_tests.ps1
├── demo_auto_restart.ps1
└── README.md
```

---

## Requirements & Windows Setup

### Docker Desktop Requirements
- **Docker Desktop for Windows** (WSL 2 backend recommended).
- Ensure Docker Desktop is running before launching the orchestrator.
- Verify Docker is responsive in PowerShell:
  ```powershell
  docker version
  ```

### Python Environment
- Python 3.10+ or Python 3.11+.

### Node.js Environment
- Node.js 18+ or 20+ and npm.

---

## Installation & Running

### Option 1: Running locally on Windows (backend/frontend development)

This mode runs the existing API and frontend. Ansible deployments and Nagios monitoring require the Docker Compose services described in Option 2; without them the dashboard explicitly reports those integrations as unavailable.

#### 1. Setup & Start Backend
Open a PowerShell terminal in the project root:
```powershell
.\run_backend.ps1
```
*Or manually:*
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8088 --reload
```
- **Backend API**: `http://localhost:8088`
- **Swagger Documentation**: `http://localhost:8088/docs`

#### 2. Start Frontend Dashboard
Open a second PowerShell terminal in the project root:
```powershell
.\run_frontend.ps1
```
*Or manually:*
```powershell
cd frontend
npm install
npm run dev
```
- **Frontend URL**: `http://localhost:5173`

---

### Option 2: Running the complete DevOps stack via Docker Compose (Recommended)

```powershell
docker compose up --build
```
- **Frontend URL**: `http://localhost:5173`
- **Backend URL**: `http://localhost:8088`
- **Nagios Core UI**: `http://localhost:8081/nagios4/` (user `nagiosadmin`; set `NAGIOSADMIN_PASSWORD` before starting)

Docker Desktop must be running in Linux-container mode. Compose starts the FastAPI backend, frontend, isolated Ansible runner, and Nagios Core. The Ansible runner uses the repository's existing Compose file and deploys/restarts the `frontend` and `nagios` services; it deliberately leaves the backend control plane running so it can retain deployment status and logs.

The backend and Ansible runner require access to the Docker Engine socket. Treat Docker socket access as privileged host access. The Nagios web port is bound to localhost; change the bind address only when you have configured appropriate network access controls.

---

## Environment Variables Configuration

Copy `.env.example` to `.env` if you need to override local defaults. Empty values are ignored by the backend and use the defaults in `backend/app/config.py`. Compose supplies its own database path and Nagios status-file path.
```ini
DATABASE_URL=
HEALTH_CHECK_INTERVAL=
MAX_RESTART_ATTEMPTS=
RESTART_BACKOFF_BASE=
API_HOST=
API_PORT=
ANSIBLE_RUNNER_CONTAINER=lightweight-orchestrator-ansible-runner
ANSIBLE_TIMEOUT_SECONDS=600
NAGIOS_STATUS_FILE=/var/lib/nagios4/status.dat
NAGIOS_STATUS_MAX_AGE_SECONDS=120
NAGIOS_RECOVERY_MAP={}
NAGIOS_RECOVERY_COOLDOWN_SECONDS=300
NAGIOS_RECOVERY_MAX_ATTEMPTS_PER_HOUR=3
NAGIOS_RECOVERY_VERIFY_TIMEOUT_SECONDS=30
NAGIOSADMIN_PASSWORD=change-me-before-exposing
```

### Ansible deployment

- `ansible/inventory.ini` targets the local Docker controller; `ansible/requirements.yml` pins the `community.docker` collection.
- `ansible/playbooks/deploy.yml` validates Docker/Compose and has fixed `deploy` and `restart` tags. The backend accepts only these two actions; it never accepts arbitrary commands.
- In the complete Compose setup, the backend invokes `ansible-playbook` via Docker exec in the dedicated runner. The runner mounts the project read-only and Docker socket for orchestration.
- Deployment status and complete playbook output are stored in the `deployments` SQLite table. Jobs have a configurable timeout and only one can run at a time.

Manual playbook run from the runner:
```powershell
docker exec lightweight-orchestrator-ansible-runner ansible-playbook -i /workspace/ansible/inventory.ini /workspace/ansible/playbooks/deploy.yml --tags deploy
docker exec lightweight-orchestrator-ansible-runner ansible-playbook -i /workspace/ansible/inventory.ini /workspace/ansible/playbooks/deploy.yml --tags restart
```

Trigger and inspect a deployment through the API:
```powershell
$deployment = Invoke-RestMethod -Method Post -Uri http://localhost:8088/api/deployments -ContentType 'application/json' -Body '{"action":"deploy"}'
Invoke-RestMethod "http://localhost:8088/api/deployments/$($deployment.id)"
Invoke-RestMethod http://localhost:8088/api/monitoring | ConvertTo-Json -Depth 6
```

### Nagios monitoring and notifications

- Nagios Core checks the FastAPI `/api/health` HTTP endpoint, the frontend `/` HTTP endpoint, and the Nagios web listener every minute, retries failures, and records real plugin responses. The UI is at `http://localhost:8081/nagios4/`.
- The backend reads Nagios Core's actual `/var/lib/nagios4/status.dat` through a read-only shared volume. If the file is absent, unreadable, or stale, the API reports monitoring as unavailable instead of inventing a status.
- Service alert notifications are enabled for warning, unknown, critical/down, and recovery states. Configure an MTA/SMTP relay and the `nagiosadmin` contact email in `nagios/conf.d/orchestrator.cfg` for message delivery; dashboard alerts work independently of email delivery.
- To enable controlled restarts, set `NAGIOS_RECOVERY_MAP` to a JSON object mapping an exact Nagios service key to an existing managed-container name. Example: `{"orchestrator-backend/FastAPI API":"api-container"}`. Do not map the backend API to unrelated containers. Unmapped services are never restarted. Mapped containers use Nagios as their restart authority, with a 5-minute cooldown and a maximum of 3 attempts per hour by default.
- Monitoring checks, alert transitions, deployment results, and recovery events are persisted in SQLite. Compose stores the database and Nagios runtime state in named volumes.

To try a configured recovery, register the target container in the dashboard, add its monitored Nagios service key to `NAGIOS_RECOVERY_MAP` in `.env`, then recreate the backend so it loads that setting:
```powershell
docker compose up -d --force-recreate backend
```
Nagios must report that mapped service as `DOWN`; WARNING and UNKNOWN do not trigger recovery. The dashboard records whether restart and post-restart health verification succeeded.

---

## API Endpoints Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Orchestrator health and Docker connection status |
| `GET` | `/api/system/stats` | Cluster summary counters (running, healthy, restarts) |
| `GET` | `/api/system/stream` | Server-Sent Events (SSE) stream for real-time monitor ticks |
| `GET` | `/api/containers` | List all managed containers with live status |
| `POST` | `/api/containers` | Register & deploy a new container |
| `GET` | `/api/containers/{id}` | Inspect detailed container metadata and audit history |
| `POST` | `/api/containers/{id}/start` | Manually start container |
| `POST` | `/api/containers/{id}/stop` | Manually stop container (sets desired_state="stopped") |
| `POST` | `/api/containers/{id}/restart` | Manually restart container |
| `DELETE` | `/api/containers/{id}` | Stop and remove container from Docker and orchestrator |
| `GET` | `/api/containers/{id}/logs` | Fetch stdout/stderr container logs (supports `?tail=200`) |
| `GET` | `/api/containers/{id}/stats` | Fetch real Docker CPU, memory, network, and block I/O |
| `GET` | `/api/containers/{id}/events` | Fetch full lifecycle event audit trail |
| `POST` | `/api/containers/{id}/update` | Execute safe rolling update to a new image tag |
| `POST` | `/api/containers/{id}/reset-restarts` | Reset restart counter and backoff timer |
| `POST` | `/api/deployments` | Start a fixed Ansible `deploy` or `restart` playbook |
| `GET` | `/api/deployments` | List deployment status, logs, errors, and history |
| `GET` | `/api/deployments/{id}` | Get one deployment execution |
| `GET` | `/api/monitoring` | Read actual Nagios services, alerts, and history (includes `available`) |
| `GET` | `/api/monitoring/alerts` | Return active Nagios alerts with monitoring availability |
| `GET` | `/api/monitoring/history` | List persisted Nagios service checks |
| `GET` | `/api/recovery/events` | List Nagios-triggered recovery actions |

---

## Automated Hackathon Demo Scenario

To execute the complete end-to-end hackathon demonstration scenario:

```powershell
powershell -ExecutionPolicy Bypass -File .\demo_auto_restart.ps1
```

### Manual Demo Walkthrough:

1. **Open Dashboard**: Navigate to `http://localhost:5173`.
2. **Deploy Container**:
   - Click **Deploy Container**.
   - Set Name: `demo-nginx`.
   - Set Image: `nginx:alpine`.
   - Set Host Port: `8089` (or any free port).
   - Set Container Port: `80`.
   - Check **Autonomous Auto-Restart**.
   - Health Check: Select **HTTP Probe** (`/`).
   - Click **Deploy Container**.
3. **Verify State**: Dashboard displays `demo-nginx`, status `running`, health `Healthy`.
4. **Trigger Crash**: In an external terminal, run:
   ```powershell
   docker kill demo-nginx
   ```
5. **Observe Auto-Detection**:
   - Within the 5-second interval, status turns `restarting` / `unhealthy`.
   - Event `HEALTH_CHECK_FAILED` and `AUTO_RESTART` are registered.
6. **Observe Self-Healing**:
   - Restart count increments: `0 -> 1`.
   - Container starts and HTTP probe succeeds.
   - Status transitions back to `running` / `Healthy`.
   - Event `CONTAINER_RECOVERED` is recorded in the event history.
7. **View Telemetry & Logs**:
   - Click **Inspect & Metrics** to inspect live CPU %, Memory, and recent access logs.

### Pod Manifest CLI

The project also provides a Kubernetes-style manifest workflow for the problem statement:

```powershell
.\.venv\Scripts\python.exe .\orchestrator_cli.py apply .\manifests\demo-pod.yaml
.\.venv\Scripts\python.exe .\orchestrator_cli.py get
.\.venv\Scripts\python.exe .\orchestrator_cli.py delete demo-nginx
```

The CLI supports `Pod` manifests with one container, image, environment variables, container ports, an optional host port, and HTTP liveness probes. Re-applying an existing manifest updates its image through the rolling-update endpoint.

---

## Running Automated Tests

Run the complete test suite:
```powershell
.\run_tests.ps1
```
*Or directly with pytest:*
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Integration coverage

The API, parser, and recovery tests run without a Docker daemon. `backend/tests/test_docker_integration.py` requires a live Docker Engine. Actual Ansible and Nagios execution also requires building and starting the Compose services. To check a real Nagios failure, stop the backend, wait for Nagios's configured retries, inspect the Nagios UI, and start the backend again:
```powershell
docker compose stop backend
# Wait for the Nagios host/service retries, then check http://localhost:8081/nagios4/
docker compose start backend
```

DevOps integration unit/API tests:
```powershell
.\.venv\Scripts\python.exe -m pytest -q backend\tests\test_devops_services.py backend\tests\test_api.py
```
These tests verify Nagios status parsing, alert transitions, mapped recovery safeguards, and fixed Ansible runner arguments. To verify the real Ansible runner and Nagios Core, Docker Desktop must be running; start the complete Compose stack, then use the deployment buttons and Nagios UI. The UI reports unavailable status if Nagios has not produced fresh status data.

---

## Known Limitations

1. **Single-Host Port Binding in Rolling Updates**:
   - Because single-node Docker cannot bind two distinct containers to the exact same host port simultaneously on the same network interface, rolling updates perform a fast verification container probe on a dynamic staging port before executing a sub-second atomic container replacement. True zero-downtime port switching requires an external reverse proxy (e.g. Traefik or Envoy).
2. **Windows Process Containers**:
   - The orchestrator defaults to Linux containers managed through Docker Desktop WSL 2 on Windows. Windows-native container mode requires Windows Server containers.
