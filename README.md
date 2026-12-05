# AETHEROPS 🚀
> **Stateful, Event-Driven Multi-Agent Control Center for Enterprise AI Operations**

[![Python](https://img.shields.io/badge/Python-3.11%2B-brightgreen)](README.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-teal)](README.md)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.0.25-orange)](README.md)
[![Google_Gemini](https://img.shields.io/badge/Gemini_API-1.5_Flash-blue)](README.md)
[![React](https://img.shields.io/badge/React-18.2-blue)](README.md)
[![React_Flow](https://img.shields.io/badge/React_Flow-%40xyflow%2Freact-purple)](README.md)

---

## 📌 Project Overview
**AetherOps** is an autonomous multi-agent operational platform built to resolve standard AI bottlenecks like hallucinations, unhandled runtime code crashes, and lack of execution feedback.

Instead of generating simple text output through a single prompt, AetherOps decomposes user goals into an ordered **Directed Acyclic Graph (DAG)** and delegates tasks across 5 specialized LLM agents. Generated code runs inside an **isolated Python subprocess sandbox**, capturing `stdout`, `stderr`, and exit status codes while streaming real-time telemetry and terminal logs to the UI. If a runtime crash occurs, a **Closed-Loop Self-Healing mechanism** captures the traceback and routes it back to the Coder Agent for automatic refactoring without human intervention.

---

## 👥 Team Work Distribution

| Team Member | Module Assigned | Scope & Deliverables | Status |
| :--- | :--- | :--- | :--- |
| **Member 1** | **Core Backend & Dashboard 1** | Central LangGraph state machine, Google Gemini LLM API, WebSockets hub, React Flow DAG Canvas, Mini Task Manager, Code Editor/Viewer, and Pipeline Report Export. | **Completed & Tested** |
| **Member 2** | **Dashboard 2 (AgentOps Telemetry)** | Real-time observability dashboard (`ws://localhost:8000/ws/telemetry`), `Recharts` Bar/Area analytics for token burn & latency, API cost & self-healing ratio cards, and live filtered subprocess terminal stream. | **Completed & Tested** |
| **Member 3** | **Dashboard 3 (Security & HITL)** | Human-in-the-Loop (HITL) approval gates, guardrail policy enforcement, dangerous command blocking (`rm -rf`, `os.system`, raw sockets), and manual prompt injection controls. | *Integration Slot Ready* |

---

## 📋 Module Breakdown by Member

### 1. Member 1: Core Architecture & Dashboard 1
- **LangGraph Multi-Agent Engine**: 5-agent state graph (Supervisor, Coder, Auditor, Sandbox Runner, Reviewer).
- **Google Gemini LLM Service**: Live code synthesis (`backend/app/llm.py`) with safe offline fallback mode.
- **Full-Duplex WebSockets**: Real-time event broadcasting (`/ws/dag`) to connected frontend dashboards.
- **Dashboard 1 (DAG Canvas)**: Interactive React Flow graph, Mini Task Manager, code viewer/editor, self-healing demo, Light/Dark mode, and execution report export.

### 2. Member 2: AgentOps Telemetry & Sandbox Monitor (Dashboard 2)
- **Live WebSocket Telemetry (`/ws/telemetry`)**: Auto-reconnecting stream handling `RUN_RESET`, `TERMINAL_STREAM`, and `TELEMETRY_UPDATE` events with Listen/Pause toggle and state persistence across tab switches.
- **KPI Metric Cards**: Real-time tracking for Total Token Burn (prompt vs completion breakdown), Estimated API Cost (`$`), Avg Node Latency (`ms`), and Self-Healing Ratio.
- **Interactive Recharts Analytics**: `BarChart` for Token Consumption per Agent Node and `AreaChart` for Execution Latency Timeline (`ms`).
- **Live Subprocess Terminal Stream**: Real-time line-by-line `stdout`/`stderr` streaming from `SandboxRunner` with `ALL`, `EXEC`, `INFO`, `STDERR`, `HEAL` filter tabs, Copy Logs, and Clear Terminal controls.

### 3. Member 3: Security & HITL Governance (Dashboard 3)
- **Guardrail Policy Rules**: Regex and pattern-based interceptor for hazardous commands and unauthorized file/network access.
- **HITL Approval Gate**: State machine pause/resume mechanism allowing human evaluators to Approve or Reject flagged agent actions.
- **Mid-Flight Prompt Injection**: Interface allowing operators to inject custom corrective prompts before execution continues.
- **Security Audit Logs**: Persistent logging of all security scan decisions and human approvals.

---

## 🤝 Internal Team Reference (Hinglish)

- **Member 1 (Done):**
  - Core backend (`FastAPI` + `LangGraph`), Gemini LLM service (`backend/app/llm.py`), WebSocket hub, aur **Dashboard 1** (React Flow canvas, Mini Task Manager, Code Editor/Viewer, Pipeline Report Export, Light/Dark mode) complete kar diya hai.

- **Member 2 (Done):**
  - **Dashboard 2 (`frontend/src/components/Dashboard2_Placeholder.jsx`)** complete aur live tested hai.
  - `/ws/telemetry` WebSocket endpoint (`backend/app/main.py`) aur real-time line-by-line subprocess streaming (`backend/app/sandbox/runner.py`) integrate kiya gaya hai.
  - `Recharts` graphs (BarChart + AreaChart), 4 KPI cards, aur filterable Live Terminal Stream (`ALL`, `EXEC`, `INFO`, `STDERR`, `HEAL`) implement ho chuke hain. Tab switch karne par bhi data lost nahi hota (`App.jsx`).

- **Member 3 (Aapka Kaam):**
  - Repo pull/clone karein (`frontend/` me `npm install` zaroor chalayein kyunki `recharts` add hua hai) aur `frontend/src/components/Dashboard3_Placeholder.jsx` me kaam shuru karein.
  - Security policies define karein (jaise prohibited keywords: `rm -rf`, `os.system`, `subprocess`, unauthorized network calls) aur `backend/app/graph/orchestrator.py` ke `node-auditor` se connect karein.
  - Jab koi restricted call flag ho, toh execution pause ho (`hitl_paused`) aur Dashboard 3 par **Approve**, **Reject**, aur **Inject Custom Prompt** ke buttons kaam karein.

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
   | DAG Canvas & Code  |            | AgentOps Telemetry |            |   HITL Security    |
   | (Member 1 - Done)  |            | (Member 2 - Done)  |            |     (Member 3)     |
   +---------+----------+            +---------+----------+            +--------------------+
             |                                 |
             +================+================+
                              | Full-Duplex WebSockets (/ws/dag & /ws/telemetry)
                              v
            +-----------------------------------+
            |          FASTAPI BACKEND          |
            |     WebSocket Broadcast Hub       |
            +-----------------+-----------------+
                              |
                              v
            +-----------------------------------+
            |      LANGGRAPH ORCHESTRATOR       |
            |  - Supervisor Planner Agent       |
            |  - Coder Agent (Google Gemini)    |
            |  - Security Auditor Agent         |
            |  - Sandbox Execution Runner       |
            |  - Reviewer Agent                 |
            +-----------------+-----------------+
                              |
                              v
            +-----------------------------------+
            |   SUBPROCESS EXECUTION SANDBOX    |
            | Streams stdout/stderr line-by-line|
            | Broadcasts Token & Latency Metrics|
            +-----------------------------------+
```

---

## 📂 Project Directory Structure

```text
aetherops/
├── backend/                       # Backend Engine (Python 3.11 + FastAPI)
│   ├── app/
│   │   ├── main.py                # Server entrypoint (REST APIs, /ws/dag & /ws/telemetry)
│   │   ├── llm.py                 # Google Gemini LLM service with fail-safe fallback
│   │   ├── config.py              # App settings & environment variable loader
│   │   ├── websocket_manager.py   # Full-duplex real-time state sync dispatcher
│   │   ├── graph/
│   │   │   ├── orchestrator.py    # LangGraph state machine & telemetry/log emitters
│   │   │   └── state.py           # DAG node, edge, and execution state schemas
│   │   └── sandbox/
│   │       └── runner.py          # Isolated subprocess runner & live telemetry streamer
│   ├── .env.example               # Template for Gemini API key configuration
│   └── requirements.txt           # Python backend dependencies
│
├── frontend/                      # Frontend UI (React + Vite + TailwindCSS)
│   ├── src/
│   │   ├── App.jsx                # Persistent multi-tab shell & Light/Dark mode switcher
│   │   ├── index.css              # Custom styling & scrollbar design
│   │   └── components/
│   │       ├── Dashboard1_DagCanvas.jsx   # [Member 1] React Flow DAG Canvas, Task Manager, Code Panel
│   │       ├── Dashboard2_Placeholder.jsx # [Member 2] AgentOps Telemetry Charts & Live Terminal
│   │       └── Dashboard3_Placeholder.jsx # [Member 3] Security & HITL Terminal Slot
│   └── package.json               # Frontend dependencies (@xyflow/react, recharts, lucide-react)
│
└── README.md                      # Project documentation & team workflow
```

---

## ⚡ Quickstart Guide (Run in 2 Steps)

### Step 1: Start Backend (Terminal 1)
```bash
cd backend
pip install -r requirements.txt
python -m app.main
```
> Backend runs at: `http://localhost:8000` (API Docs: `http://localhost:8000/docs`)

### Step 2: Start Frontend (Terminal 2)
```bash
cd frontend
npm install
npm run dev
```
> Frontend opens at: `http://localhost:5173`

---

## 🔌 API & WebSocket Endpoints

- `GET /api/health` — Backend service health check.
- `POST /api/dag/create` — Decomposes goal into a DAG and resets active telemetry run state.
- `POST /api/dag/step` — Executes the next pending agent node and streams updates.
- `WS /ws/dag` — Streams DAG node state transitions and artifacts to Dashboard 1.
- `WS /ws/telemetry` — Streams `RUN_RESET`, `TERMINAL_STREAM`, and `TELEMETRY_UPDATE` events to Dashboard 2.

---

## 🔑 Environment Configuration (Optional)
AetherOps includes an automatic fail-safe fallback. If no API key is provided, the system seamlessly runs in local deterministic mode.

To enable **Live AI Code Synthesis** using Google Gemini:
1. Create a `.env` file inside `backend/`:
   ```bash
   cp backend/.env.example backend/.env
   ```
2. Add your free Google Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
*(Free key available at: [Google AI Studio](https://aistudio.google.com/))*
