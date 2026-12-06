
from typing import Optional
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.websocket_manager import ws_manager
from app.graph.orchestrator import orchestrator
from app.sandbox.runner import sandbox_runner
from app.security.hitl import hitl_guard

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateTaskRequest(BaseModel):
    user_goal: str


class StepTaskRequest(BaseModel):
    task_id: str


class HITLResolveRequest(BaseModel):
    task_id: str
    decision: str
    custom_prompt: Optional[str] = ""


class PolicyToggleRequest(BaseModel):
    policy_id: str
    enabled: Optional[bool] = None


@app.get("/api/health")
def health_check():
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION
    }


@app.post("/api/dag/create")
async def create_dag_task(req: CreateTaskRequest):
    goal = req.user_goal.strip()
    if not goal:
        raise HTTPException(status_code=400, detail="User goal prompt cannot be empty.")

    state = orchestrator.create_task_dag(goal)
    await sandbox_runner.reset_for_new_run(run_id=state.task_id, goal=goal)
    return {
        "success": True,
        "task_id": state.task_id,
        "state": state.dict()
    }


@app.post("/api/dag/step")
async def step_dag_task(req: StepTaskRequest):
    try:
        result = await orchestrator.execute_next_node(req.task_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.websocket("/ws/dag")
async def websocket_dag_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@app.websocket("/ws/telemetry")
async def websocket_telemetry_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@app.get("/api/security/status")
def get_security_status():
    return hitl_guard.get_status_snapshot()


@app.post("/api/security/policies/toggle")
async def toggle_security_policy(req: PolicyToggleRequest):
    updated = hitl_guard.toggle_policy(req.policy_id, req.enabled)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Policy {req.policy_id} not found.")
    snapshot = hitl_guard.get_status_snapshot()
    await ws_manager.broadcast({"type": "POLICY_UPDATED", "snapshot": snapshot})
    return {"success": True, "policy": updated, "snapshot": snapshot}


@app.post("/api/security/hitl/resolve")
async def resolve_hitl_interrupt(req: HITLResolveRequest):
    try:
        return await orchestrator.resolve_hitl(req.task_id, req.decision, req.custom_prompt or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/security/hitl/simulate")
async def simulate_hitl_interrupt():
    return await orchestrator.create_hitl_simulation()


@app.websocket("/ws/security")
async def websocket_security_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)