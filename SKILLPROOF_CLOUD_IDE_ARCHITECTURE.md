# SkillProof Cloud IDE & Secure Execution Platform — Architecture & Implementation Plan

## 1. Complete System Architecture

SkillProof is split into logically separated control-plane, execution-plane, and frontend layers. **Browser clients never communicate directly with Docker, gVisor, Firecracker, or sandbox containers.** All browser requests terminate at the SkillProof API or Terminal Gateway, which authenticate via Clerk JWT and enforce per-developer ownership.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         React + Monaco + xterm.js                       │
│                    (Browser Client — localhost:5173)                    │
└───────────────┬─────────────────────────────────────┬───────────────────┘
                │ HTTPS (Clerk JWT)                   │ WSS (Clerk JWT)
                ▼                                     ▼
┌───────────────────────────────┐     ┌───────────────────────────────────┐
│     SkillProof Core API       │     │         Terminal Gateway          │
│ (FastAPI, Auth, Challenges,   │     │ (WebSocket PTY proxy, resize,     │
│  Submissions, Reports, RBAC)  │     │  heartbeat, idle activity touch)  │
└──────┬────────────────┬───────┘     └───────────────┬───────────────────┘
       │                │                             │
       ▼                ▼                             │ Internal Auth
┌─────────────┐  ┌────────────────────────────────────▼───────────────────┐
│ PostgreSQL  │  │               Workspace Orchestrator                   │
│ (Users,     │  │ (Concurrency caps, TTL/Reaper, Snapshot freeze,       │
│  Challenges,│  │  Template Registry, SandboxRuntime abstraction)        │
│  Workspaces,│  └───────────────┬────────────────────────┬───────────────┘
│  Reports)   │                  │                        │
└─────────────┘                  ▼                        ▼
       ▲         ┌───────────────────────────┐  ┌─────────────────────────┐
       │         │  Interactive Sandboxes    │  │   Evaluation Engine     │
       │         │  (OCI/gVisor/Firecracker) │  │  (RabbitMQ Consumer ->  │
       │         │  1 per active user, TTL   │  │   Clean Eval Sandbox -> │
       │         │  bounded, network-capped  │  │   Hidden Tests ->       │
       │         └───────────────────────────┘  │   EvidenceReport)       │
       └────────────────────────────────────────┴─────────────────────────┘
```

### Reused vs. Built from Scratch
- **Reused:**
  - FastAPI app, Clerk JWT verification (`require_auth`, `get_current_db_user`, `require_admin`), PostgreSQL 17 + SQLAlchemy Async, RabbitMQ (`aio-pika`), `Challenge` / `TestCase` / `Skill` / `Submission` / `EvidenceReport` / `UserSkill` models, and React + Clerk frontend.
- **Built from Scratch:**
  - `SandboxRuntime` abstraction + `DockerSandboxRuntime` (rootless OCI / gVisor `runsc` ready, Firecracker-compatible interface).
  - `TemplateRegistry` (declarative workspace templates for Python/FastAPI, Node/TS, React+Node, Postgres, MongoDB, Redis).
  - `WorkspaceOrchestrator` & `Workspace` DB lifecycle + concurrency limiter + TTL reaper.
  - Workspace File API (bounded, path-safe read/write/create/delete/rename inside `/workspace`).
  - `TerminalGateway` (WebSocket PTY streaming with `xterm.js`).
  - Clean `EvaluationEngine` runners (`FUNCTION_LEVEL`, `REPOSITORY_LEVEL`, `ENVIRONMENT_LEVEL`).
  - Cloud IDE Frontend (`Monaco` editor, file tree explorer, `xterm.js` terminal, submit snapshot flow).

---

## 2. Component & Service Responsibilities

| Component | Responsibilities |
| --- | --- |
| **SkillProof Core API** | Clerk auth, challenge catalog, submission API, evidence reports, dashboard, skill analytics, and proxying workspace/file requests after ownership checks. |
| **Challenge Template Registry** | Loads versioned template manifests (base image, runtime, ports, setup/test commands, resource limits, optional sidecars). |
| **Workspace Orchestrator** | Enforces per-user (1) and global concurrency caps, provisions sandboxes, tracks heartbeats, freezes immutable snapshots on submit, and triggers cleanup. |
| **Sandbox Runtime** | Abstract execution driver (`provision`, `exec_command`, `open_pty`, `get_stats`, `destroy`) backed by rootless OCI / gVisor `runsc` today and Firecracker microVMs later. |
| **Terminal Gateway** | Authenticates WebSocket connections, validates `workspace_id` ownership, bridges `xterm.js` I/O to container PTY, enforces idle timeout & output rate limits. |
| **Evaluation Engine** | Consumes `submission.evaluate` from RabbitMQ, freezes/fetches snapshot, boots a *brand-new* clean sandbox, mounts hidden tests read-only, runs deterministic checks, saves `SubmissionResult` + `EvidenceReport` + `UserSkill`, destroys sandbox. |

---

## 3. Database Schema Changes

1. **`workspaces` table (`Workspace` model):**
   - `id` (UUID PK), `user_id` (FK → `user.id`), `challenge_id` (FK → `challenges.id`)
   - `template_id` (`VARCHAR(64)`), `runtime_id` (`VARCHAR(128)`, nullable — container/VM ID)
   - `host_workspace_path` (`VARCHAR(512)` — isolated per-workspace directory)
   - `status` (`PROVISIONING` | `READY` | `ACTIVE` | `SNAPSHOTTING` | `EXPIRED` | `DESTROYED` | `FAILED`)
   - `cpu_limit` (`FLOAT`), `memory_limit_mb` (`INTEGER`), `pids_limit` (`INTEGER`)
   - `last_activity_at` (`TIMESTAMPTZ`), `expires_at` (`TIMESTAMPTZ`), `created_at`, `destroyed_at`
2. **`workspace_snapshots` table:**
   - `id` (UUID PK), `workspace_id` (FK → `workspaces.id`), `submission_id` (FK → `submissions.id`), `archive_path` (`VARCHAR(512)`), `sha256` (`CHAR(64)`), `size_bytes` (`INTEGER`), `created_at`
3. **`execution_audits` table:**
   - `id` (UUID PK), `workspace_id`, `user_id`, `action` (`PROVISION` | `EXEC` | `SNAPSHOT` | `DESTROY` | `EVALUATE`), `command_redacted` (`TEXT`), `exit_code` (`INTEGER`), `duration_ms` (`INTEGER`), `created_at`
4. **`submissions` additions:**
   - `workspace_id` (FK → `workspaces.id`, nullable), `snapshot_id` (FK → `workspace_snapshots.id`, nullable)

---

## 4. API Endpoint Specifications

### Workspace & File APIs (Authenticated Developer, Owner-Scoped)
- `POST /api/v1/workspaces/` — Provision (or resume active) workspace for `{ challenge_id }`. Returns `201` with workspace metadata & file tree. Returns `429` if global capacity reached.
- `GET /api/v1/workspaces/{workspace_id}` — Get workspace status, limits, and TTL.
- `DELETE /api/v1/workspaces/{workspace_id}` — Destroy workspace immediately.
- `GET /api/v1/workspaces/{workspace_id}/files` — List directory tree inside `/workspace`.
- `GET /api/v1/workspaces/{workspace_id}/files/content?path=...` — Read file content (bounded size, traversal-safe).
- `PUT /api/v1/workspaces/{workspace_id}/files/content` — Write/create file `{ path, content }`.
- `POST /api/v1/workspaces/{workspace_id}/files/rename` — Rename/move file `{ old_path, new_path }`.
- `DELETE /api/v1/workspaces/{workspace_id}/files?path=...` — Delete file or directory.
- `POST /api/v1/workspaces/{workspace_id}/submit` — Freeze immutable snapshot, create `Submission`, publish `submission.evaluate` to RabbitMQ, return `202` with `submission_id`.

### Internal Orchestrator Boundary
- Browser never calls `DockerSandboxRuntime` or host filesystem directly; all calls pass through authenticated FastAPI dependencies (`get_current_db_user`) and strict path canonicalization.

---

## 5. WebSocket Protocol (`/ws/workspaces/{workspace_id}/terminal`)

- **Handshake:** Client connects with `?token=<clerk_session_jwt>` (or `Sec-WebSocket-Protocol` bearer). Gateway verifies JWT, checks `Workspace.user_id == current_user.id` and `status in {READY, ACTIVE}`, then attaches PTY.
- **Client → Server JSON Frames:**
  - `{"type": "stdin", "data": "<utf8>"}`
  - `{"type": "resize", "cols": 120, "rows": 32}` (clamped `20..300` cols, `5..120` rows)
  - `{"type": "ping"}`
- **Server → Client JSON Frames:**
  - `{"type": "stdout", "data": "<utf8>"}`
  - `{"type": "status", "status": "READY" | "EXPIRED" | "CLOSED"}`
  - `{"type": "error", "detail": "..."}`
  - `{"type": "pong"}`
- **Backpressure & Safety:** Max 64KB per inbound frame, output chunk throttling (max 512KB/s per terminal), idle timeout touch on stdin.

---

## 6. Sandbox Security Threat Model

| Threat | Mitigation |
| --- | --- |
| **Root escalation / container breakout** | Non-root UID/GID (`10001:10001`), `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, no `--privileged`, read-only rootfs (`--read-only`). |
| **Host filesystem / Docker socket access** | Zero host mounts except isolated workspace directory `/workspace`; never mount `/var/run/docker.sock`. |
| **Fork bombs & CPU/RAM exhaustion** | `--pids-limit=64`, `--cpus=0.5`–`1.0`, `--memory=256m`–`512m`, `--memory-swap=<same>` (no swap), command timeouts (`30s`–`120s`). |
| **Disk exhaustion** | Bounded `/tmp` tmpfs (`size=64m,noexec,nosuid`), workspace size quota check before snapshot/save. |
| **Network pivoting / SSRF / data exfiltration** | `--network=none` for evaluation & standard coding sandboxes; dedicated isolated bridge with egress firewall only when dependency install template explicitly permits it. |
| **Shared kernel exploits (Docker alone)** | `SandboxRuntime` supports gVisor (`--runtime=runsc` user-space kernel) in Linux production and is abstracted for Firecracker microVMs (hardware-virtualized KVM isolation). |
| **Developer tampering with hidden tests** | Hidden tests are never present in the interactive workspace; evaluation boots a clean sandbox and mounts hidden tests read-only. |

---

## 7. Workspace Lifecycle Design

```
[PROVISIONING] ──(success)──▶ [READY] ──(file edit / terminal)──▶ [ACTIVE]
      │                          │                                    │
   (error)                       └──────────────(idle TTL)────────────┤
      ▼                                                               ▼
  [FAILED] ──▶ [DESTROYED] ◀────────(reaper / user delete)────── [EXPIRED]
```

- **Concurrency Limits:** Max `1` active workspace per developer; max `4` concurrent sandboxes globally on a single student-tier node.
- **TTL & Reaper:** Default `30 min` idle timeout, `2 hour` hard max lifetime. Background reaper runs every `60s` to expire and `docker rm -f` + delete temp workspace directories.

---

## 8. Evaluation Engine Design

1. Worker consumes `submission.evaluate` from RabbitMQ (`prefetch_count=1`).
2. Loads `Submission` + `Challenge` + `WorkspaceSnapshot` (or `source_code`).
3. Provisions a **brand-new clean sandbox** (never reuses the developer's interactive container).
4. Unpacks snapshot into `/workspace` (validating zip-slip / zip-bomb limits), overlays **read-only hidden test suite**, and runs deterministic setup + test commands with hard timeout.
5. Collects structured test results (unit, integration, contract, SQL EXPLAIN, security checks), computes weighted score & verdict, saves `SubmissionResult` + `EvidenceReport` + `UserSkill` atomically, and destroys the eval sandbox in `finally`.

---

## 9. Workspace Template Specification

Declarative manifest (`TemplateSpec`) fields:
- `id` (e.g. `python-fastapi`, `node-typescript`, `react-node`, `postgres-sandbox`)
- `base_image`, `workdir` (`/workspace`)
- `default_cpus`, `default_memory_mb`, `default_pids_limit`, `network_enabled` (`False` by default)
- `setup_commands`, `test_command`, `allowed_ports`, `sidecar_services` (`postgres`, `redis`, `mongodb`)

---

## 10. Repository Folder Structure

```
backend/
├── app/
│   ├── sandbox/
│   │   ├── __init__.py
│   │   ├── runtime.py          # SandboxRuntime Protocol, SecurityPolicy, SandboxSpec, ExecResult
│   │   └── docker_runtime.py   # DockerSandboxRuntime (OCI / gVisor runsc support)
│   ├── workspaces/
│   │   ├── __init__.py
│   │   ├── templates.py        # TemplateSpec & TemplateRegistry
│   │   └── orchestrator.py     # WorkspaceOrchestrator (concurrency, lifecycle, cleanup)
│   ├── models/models.py        # + Workspace model (Phase 1)
│   └── ...
└── tests/
    └── test_phase1_sandbox.py  # Phase 1 unit + real Docker runtime tests
```

---

## 11. Implementation Phases & Dependencies

- **Phase 1 (Current):** Workspace foundation, `TemplateRegistry`, `SecurityPolicy`, `SandboxRuntime` abstraction, `DockerSandboxRuntime`, `Workspace` model, and `WorkspaceOrchestrator` with concurrency limits & tests.
- **Phase 2:** Workspace REST APIs (`/api/v1/workspaces/*`), bounded file explorer CRUD APIs, and TTL background reaper.
- **Phase 3:** Terminal Gateway WebSocket service (`/ws/workspaces/{id}/terminal`) + PTY bridge.
- **Phase 4:** Frontend Cloud IDE (Monaco Editor, File Tree Explorer, `xterm.js` terminal, Submit Snapshot button).
- **Phase 5:** Clean Evaluation Engine runners (`FUNCTION_LEVEL`, `REPOSITORY_LEVEL`, `ENVIRONMENT_LEVEL`) + snapshot freezing.
- **Phase 6:** Multi-service templates (Postgres/Redis/Mongo sidecars), gVisor `runsc` production hardening, and audit log viewer.

---

## 12. Resource Requirements & Realistic Limitations (Zero-Budget Single Node)

- **Target Host:** Single Linux VPS (4 vCPU, 8 GB RAM, 40 GB SSD) or local Docker Desktop.
- **Capacity Budget:** Reserve ~2 GB RAM for Host + Postgres + RabbitMQ + FastAPI + React. Remaining ~6 GB supports **4 concurrent sandboxes** at 512 MB–1 GB each + 1 evaluation sandbox.
- **Limitations:**
  - macOS Docker Desktop shares a Linux VM kernel without `runsc` (gVisor) — `DockerSandboxRuntime` enforces all OCI hardening flags locally and enables `--runtime=runsc` on Linux hosts where gVisor is installed.
  - Arbitrary `apt-get` / unbounded internet `pip install` inside sandboxes is disabled in zero-budget mode; templates pre-bake approved dependencies into base images.
