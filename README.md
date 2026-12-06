# AETHEROPS 🚀
> **Stateful, Event-Driven Multi-Agent Control Center**

[![Python](https://img.shields.io/badge/Python-3.11%2B-brightgreen)](README.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-teal)](README.md)
[![Gemini_API](https://img.shields.io/badge/Gemini_API-2.5_Flash-blue)](README.md)
[![React](https://img.shields.io/badge/React-18.2-blue)](README.md)
[![React_Flow](https://img.shields.io/badge/React_Flow-%40xyflow%2Freact-purple)](README.md)
[![Recharts](https://img.shields.io/badge/Recharts-3.10-orange)](README.md)

---

## 📌 Project Overview
**AetherOps** is a stateful, event-driven multi-agent orchestration platform designed to overcome single-LLM limitations such as hallucinations, lack of runtime execution feedback, and unmonitored code execution.

User prompts are decomposed into an ordered **Directed Acyclic Graph (DAG)** across five specialized agent nodes (**Supervisor Planner**, **Coder Agent**, **Security Auditor**, **Execution Sandbox Runner**, and **Reviewer Agent**). Generated Python scripts are scanned against security guardrails, executed in an **isolated subprocess sandbox**, and streamed in real time to three synchronized React dashboards over WebSockets.

---

## 🖥️ Core Dashboards & Features

### 1. Dashboard 1 — Dynamic DAG Orchestration Canvas
- **Interactive React Flow Graph**: Visualizes the 5-node execution pipeline with live state transitions (`Pending`, `Running`, `Self-Healing`, `HITL Paused`, `Completed`, `Blocked`).
- **Execution Controls**: Supports step-by-step execution (*Step*), full pipeline automation (*Auto-Run*), simulated error recovery (*Self-Healing Demo*), and canvas reset.
- **Mini Task Manager**: Add custom subtasks, toggle task statuses, and delete items directly synced with the graph.
- **Multimodal Output & Inspector**: View, edit, copy, or download synthesized Python code (`.py`), monitor execution logs, inspect per-node `stdout`/`stderr`, and export a full `.md` execution report.
- **Light & Dark Theme Toggle**: Switch cleanly between light and dark UI modes.

### 2. Dashboard 2 — AgentOps Telemetry Station
- **Real-Time WebSocket Stream (`/ws/telemetry`)**: Auto-reconnecting telemetry listener with *Listen / Pause* toggle and persistent state across tab switches.
- **KPI Metric Cards**: Tracks Total Token Burn (prompt vs. completion breakdown), Estimated API Cost (`USD`), Average Node Latency (`ms`), and Self-Healing Ratio.
- **Interactive Analytics (`Recharts`)**:
  - *Token Consumption per Agent Node* (`BarChart`)
  - *Execution Latency Timeline* (`AreaChart`)
- **Live Subprocess Terminal**: Streams line-by-line `stdout` and `stderr` output with `ALL`, `EXEC`, `INFO`, `STDERR`, and `HEAL` filters, plus Copy and Clear controls.

### 3. Dashboard 3 — Human-in-the-Loop (HITL) Security Terminal
- **Static Guardrail Policy Engine (`SEC-01` – `SEC-04`)**: Scans generated code for shell/exec calls (`os.system`, `subprocess`, `eval`), destructive file operations, external network/socket calls, and environment access, with live policy toggles.
- **Approval Breakpoints**: Automatically pauses execution (`hitl_paused`) when restricted code is detected and streams an alert over `/ws/security`.
- **Human Intervention Controls**: Allows operators to **Approve & Resume**, **Reject & Abort**, or **Inject Prompt** to re-synthesize safer code, plus a 1-click **Simulate HITL Intercept** mode.
- **Security Audit Trail**: Chronological log of `PASSED`, `FLAGGED`, `APPROVED`, `REJECTED`, and `PROMPT_INJECTED` events.

---

## 🏗️ System Architecture

```text
                        +---------------------------------------------+
                        |        REACT MULTI-DASHBOARD FRONTEND       |
                        +----------------------+----------------------+
                                               |
             +---------------------------------+---------------------------------+
             |                                 |                                 |
             v                                 v                                 v
   +--------------------+            +--------------------+            +--------------------+
   |    DASHBOARD 1     |            |    DASHBOARD 2     |            |    DASHBOARD 3     |
   |  DAG Canvas & Code |            | AgentOps Telemetry |            |   Security & HITL  |
   +---------+----------+            +---------+----------+            +---------+----------+
             |                                 |                                 |
             +=================================+=================================+
                              | Full-Duplex WebSockets (/ws/dag, /ws/telemetry, /ws/security)
                              v
            +-----------------------------------+
            |          FASTAPI BACKEND          |
            |     WebSocket Broadcast Hub       |
            +-----------------+-----------------+
                              |
                              v
            +-----------------------------------+
            |      STATE GRAPH ORCHESTRATOR     |
            |  - Supervisor Planner             |
            |  - Coder Agent (Google Gemini)    |
            |  - Security Auditor (HITL Guard)  |
            |  - Execution Sandbox Runner       |
            |  - Reviewer Agent                 |
            +-----------------+-----------------+
                              |
                              v
            +-----------------------------------+
            |   SUBPROCESS EXECUTION SANDBOX    |
            |  Streams stdout/stderr & Metrics  |
            +-----------------------------------+
```

---

## 📂 Project Directory Structure

```text
aetherops/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, REST APIs & WebSocket routes
│   │   ├── config.py              # Settings & .env loader
│   │   ├── llm.py                 # Google Gemini code synthesis with offline fallback
│   │   ├── websocket_manager.py   # WebSocket connection & broadcast manager
│   │   ├── graph/
│   │   │   ├── state.py           # Pydantic graph & node state schemas
│   │   │   └── orchestrator.py    # 5-node workflow engine & HITL resolution logic
│   │   ├── sandbox/
│   │   │   └── runner.py          # Isolated subprocess runner & telemetry streamer
│   │   └── security/
│   │       └── hitl.py            # Guardrail rules, interrupt state & audit log store
│   ├── .env.example               # Environment variable template
│   └── requirements.txt           # Python dependencies
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx                # Persistent multi-tab shell & Light/Dark toggle
│   │   ├── index.css              # Theme styles & custom scrollbars
│   │   └── components/
│   │       ├── Dashboard1_DagCanvas.jsx   # Dashboard 1: DAG Canvas & Multimodal Viewer
│   │       ├── Dashboard2_Placeholder.jsx # Dashboard 2: AgentOps Telemetry & Live Logs
│   │       └── Dashboard3_Placeholder.jsx # Dashboard 3: Security & HITL Terminal
│   └── package.json               # Frontend dependencies
│
└── README.md
```

---

## ⚡ Quickstart Guide

### 1. Start Backend
```bash
cd backend
pip install -r requirements.txt
python -m app.main
```
> Runs on `http://localhost:8000` (API Docs: `http://localhost:8000/docs`)

### 2. Start Frontend
```bash
cd frontend
npm install
npm run dev
```
> Opens on `http://localhost:5173`

---

## 🔌 API & WebSocket Endpoints

- `GET /api/health` — Backend health check.
- `POST /api/dag/create` — Creates a task DAG and resets active telemetry run state.
- `POST /api/dag/step` — Executes the next pending node in the DAG.
- `GET /api/security/status` — Returns active guardrail policies, pending HITL interrupts, and audit logs.
- `POST /api/security/policies/toggle` — Enables or disables a guardrail policy rule.
- `POST /api/security/hitl/resolve` — Resolves a paused HITL interrupt (`approve`, `reject`, or `inject`).
- `POST /api/security/hitl/simulate` — Triggers a simulated HITL security interrupt for testing.
- `WS /ws/dag` | `WS /ws/telemetry` | `WS /ws/security` — Real-time event streams across all three dashboards.

---

## 🔑 Environment Configuration (Optional)
AetherOps includes a goal-aware offline fallback, so the platform runs without requiring an API key.

To enable live code generation with Google Gemini:
1. Copy `backend/.env.example` to `backend/.env`.
2. Set your key:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```
