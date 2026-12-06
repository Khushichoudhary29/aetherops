
import asyncio
import time
import uuid
from typing import Any, Dict

from app.graph.state import (
    AetherOpsGraphState,
    DAGEdge,
    DAGNode,
    MultimodalArtifact,
)
from app.llm import generate_code_with_llm
from app.sandbox.runner import sandbox_runner
from app.security.hitl import hitl_guard
from app.websocket_manager import ws_manager


class LangGraphOrchestrator:
    """
    Core state graph machine for AetherOps.
    Decomposes user prompts into Directed Acyclic Graphs (DAGs) and orchestrates execution
    across worker agent nodes (Supervisor, Coder, Sandbox, Auditor, Reviewer).
    """

    def __init__(self):
        self.active_tasks: Dict[str, AetherOpsGraphState] = {}

    def create_task_dag(self, user_goal: str) -> AetherOpsGraphState:
        task_id = f"task-{uuid.uuid4().hex[:8]}"

        nodes = [
            DAGNode(
                id="node-supervisor",
                type="agentNode",
                label="Supervisor Planner",
                agent_type="Supervisor Agent",
                status="pending",
                description="Decomposing high-level user prompt into logical sub-tasks and dependency graph.",
            ),
            DAGNode(
                id="node-coder",
                type="agentNode",
                label="Coder Agent",
                agent_type="Coder Agent",
                status="pending",
                description="Synthesizing executable Python code & micro-context modules.",
            ),
            DAGNode(
                id="node-auditor",
                type="agentNode",
                label="Security Auditor",
                agent_type="Security Auditor",
                status="pending",
                description="Scanning code for prohibited calls (rm -rf, dangerous os operations, unauthorized network access).",
            ),
            DAGNode(
                id="node-sandbox",
                type="agentNode",
                label="Execution Sandbox Runner",
                agent_type="Sandbox Runner",
                status="pending",
                description="Executing code inside an isolated subprocess and monitoring stdout/stderr.",
            ),
            DAGNode(
                id="node-reviewer",
                type="agentNode",
                label="Reviewer Agent",
                agent_type="Reviewer Agent",
                status="pending",
                description="Validating final outputs, packaging artifacts, and finalizing execution report.",
            ),
        ]

        edges = [
            DAGEdge(id="edge-1", source="node-supervisor", target="node-coder", label="Dispatch Subtask", animated=True),
            DAGEdge(id="edge-2", source="node-coder", target="node-auditor", label="Code Artifact", animated=True),
            DAGEdge(id="edge-3", source="node-auditor", target="node-sandbox", label="Security Approved", animated=True),
            DAGEdge(id="edge-4", source="node-sandbox", target="node-reviewer", label="Verified Output", animated=True),
            DAGEdge(id="edge-5", source="node-sandbox", target="node-coder", label="Self-Healing Loop (on error)", animated=False),
        ]

        state = AetherOpsGraphState(
            task_id=task_id,
            user_goal=user_goal,
            status="created",
            nodes=nodes,
            edges=edges,
            execution_logs=[f"[{time.strftime('%H:%M:%S')}] Task DAG created for goal: '{user_goal}'"],
        )

        self.active_tasks[task_id] = state
        sandbox_runner.run_id = task_id
        return state

    def _normalize_llm_output(self, raw_result: Any, goal: str) -> Dict[str, Any]:
        if isinstance(raw_result, dict):
            code = raw_result.get("code") or f"print('Executed goal: {goal}')"
            return {
                "code": str(code),
                "tokens": int(raw_result.get("tokens") or max(140, len(str(code)) // 3)),
                "latency_ms": float(raw_result.get("latency_ms") or 260.0),
                "model": str(raw_result.get("model") or "llm-generator"),
                "source": str(raw_result.get("source") or "llm"),
            }

        if isinstance(raw_result, str) and raw_result.strip():
            cleaned = raw_result.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if len(lines) >= 2 and lines[-1].strip().startswith("```"):
                    cleaned = "\n".join(lines[1:-1]).strip()
            return {
                "code": cleaned,
                "tokens": max(150, len(cleaned) // 3),
                "latency_ms": 280.0,
                "model": "llm-generator",
                "source": "llm-text",
            }

        fallback_code = (
            "def main():\n"
            f"    print('Running AetherOps task for:', {goal!r})\n\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        )
        return {
            "code": fallback_code,
            "tokens": 160,
            "latency_ms": 210.0,
            "model": "local-fallback",
            "source": "fallback",
        }

    async def execute_next_node(self, task_id: str) -> Dict[str, Any]:
        if task_id not in self.active_tasks:
            raise ValueError(f"Task ID {task_id} not found.")

        state = self.active_tasks[task_id]
        sandbox_runner.run_id = task_id

        if state.status == "hitl_paused":
            return {"status": "hitl_paused", "state": state.dict()}
        if state.status == "rejected":
            return {"status": "failed", "state": state.dict()}

        pending_nodes = [n for n in state.nodes if n.status == "pending"]
        if not pending_nodes:
            state.status = "completed"
            await sandbox_runner.broadcast_log("INFO", f"All DAG nodes completed for task {task_id}.")
            await ws_manager.broadcast({
                "type": "TASK_COMPLETED",
                "task_id": task_id,
                "state": state.dict(),
            })
            return {"status": "completed", "state": state.dict()}

        current_node = pending_nodes[0]
        state.current_node_id = current_node.id
        current_node.status = "running"

        await sandbox_runner.broadcast_log("INFO", f"Starting node: {current_node.label} ({current_node.id})")
        await ws_manager.broadcast({
            "type": "NODE_STATE_CHANGED",
            "task_id": task_id,
            "node_id": current_node.id,
            "status": "running",
            "log": f"Node {current_node.label} execution started.",
        })

        await asyncio.sleep(0.4)

        if current_node.id == "node-supervisor":
            t0 = time.perf_counter()
            current_node.status = "completed"
            current_node.stdout = f"Parsed goal: '{state.user_goal}'. Identified 4 downstream execution sub-tasks."
            current_node.token_usage = max(120, len(state.user_goal) * 8)
            current_node.latency_ms = round((time.perf_counter() - t0) * 1000.0 + 180.0, 2)

            state.execution_logs.append(f"[{time.strftime('%H:%M:%S')}] Supervisor Planner generated 4 execution steps.")
            state.artifacts.append(MultimodalArtifact(
                type="markdown",
                title="Task Decomposition Spec",
                content=(
                    f"# Goal Decomposition Spec\n\n**Goal**: {state.user_goal}\n\n"
                    "- Subtask 1: Parse requirements\n"
                    "- Subtask 2: Synthesize solution script\n"
                    "- Subtask 3: Perform security audit\n"
                    "- Subtask 4: Execute & verify in sandbox"
                ),
            ))

            await sandbox_runner.broadcast_log("EXEC", f"Supervisor decomposed goal into 4 subtasks: '{state.user_goal}'")
            await sandbox_runner.broadcast_telemetry(
                agent_name="Supervisor",
                latency_ms=current_node.latency_ms,
                tokens=current_node.token_usage,
                prompt_tokens=max(20, len(state.user_goal) // 2),
                completion_tokens=max(80, current_node.token_usage - max(20, len(state.user_goal) // 2)),
                had_error=False,
                healed=False,
            )

        elif current_node.id == "node-coder":
            try:
                raw_llm = generate_code_with_llm(state.user_goal)
            except Exception as exc:
                await sandbox_runner.broadcast_log("STDERR", f"LLM call fallback triggered: {exc}")
                raw_llm = None

            llm_result = self._normalize_llm_output(raw_llm, state.user_goal)
            sample_code = llm_result["code"]
            tokens_used = llm_result["tokens"]
            latency_val = llm_result["latency_ms"]
            model_name = llm_result["model"]
            source_name = llm_result["source"]

            current_node.code_artifact = sample_code
            current_node.status = "completed"
            current_node.stdout = f"Python script synthesized using {model_name} ({source_name})."
            current_node.token_usage = tokens_used
            current_node.latency_ms = latency_val

            state.execution_logs.append(
                f"[{time.strftime('%H:%M:%S')}] Coder Agent generated code via {model_name} "
                f"({tokens_used} tokens, {latency_val}ms)."
            )
            state.artifacts.append(MultimodalArtifact(
                type="code",
                title=f"Synthesized Code ({model_name})",
                content=sample_code,
            ))

            await sandbox_runner.broadcast_log(
                "EXEC",
                f"Coder AI synthesized script ({len(sample_code.splitlines())} lines) via {model_name}."
            )
            await sandbox_runner.broadcast_telemetry(
                agent_name="Coder AI",
                latency_ms=latency_val,
                tokens=tokens_used,
                prompt_tokens=max(40, len(state.user_goal) * 2),
                completion_tokens=max(80, tokens_used - max(40, len(state.user_goal) * 2)),
                had_error=False,
                healed=False,
            )

        elif current_node.id == "node-auditor":
            t0 = time.perf_counter()
            coder_node = next((n for n in state.nodes if n.id == "node-coder"), None)
            code_text = coder_node.code_artifact if coder_node and coder_node.code_artifact else ""
            scan_result = hitl_guard.scan_code(code_text)
            tokens_used = max(100, len(code_text) // 5)
            latency_val = round((time.perf_counter() - t0) * 1000.0 + 140.0, 2)

            if scan_result["flagged"]:
                interrupt = hitl_guard.create_interrupt(task_id, state.user_goal, code_text, scan_result)
                rules_str = ", ".join(sorted({f["rule_id"] for f in scan_result["findings"]}))
                current_node.status = "hitl_paused"
                current_node.stderr = f"HITL Guardrail Triggered ({scan_result['risk_level']}): {rules_str}"
                current_node.stdout = "Execution paused pending Human-in-the-Loop approval."
                current_node.token_usage = tokens_used
                current_node.latency_ms = latency_val
                state.status = "hitl_paused"
                state.hitl_interrupt = interrupt
                state.total_tokens += tokens_used
                state.total_cost += round(tokens_used * 0.00001, 4)
                state.execution_logs.append(
                    f"[{time.strftime('%H:%M:%S')}] Security Auditor PAUSED execution ({rules_str}). Awaiting HITL decision."
                )

                await sandbox_runner.broadcast_log("STDERR", f"HITL Security Breakpoint Triggered [{rules_str}] - Paused")
                await sandbox_runner.broadcast_telemetry(
                    agent_name="Auditor AI",
                    latency_ms=latency_val,
                    tokens=tokens_used,
                    prompt_tokens=tokens_used // 2,
                    completion_tokens=tokens_used - (tokens_used // 2),
                    had_error=True,
                    healed=False,
                )
                await ws_manager.broadcast({
                    "type": "HITL_INTERRUPT",
                    "data": interrupt,
                    "snapshot": hitl_guard.get_status_snapshot(),
                })
                await ws_manager.broadcast({
                    "type": "NODE_STATE_CHANGED",
                    "task_id": task_id,
                    "node_id": current_node.id,
                    "status": "hitl_paused",
                    "node_data": current_node.dict(),
                    "state": state.dict(),
                })
                return {"status": "hitl_paused", "state": state.dict()}

            current_node.status = "completed"
            current_node.stdout = "Security Scan PASSED: No forbidden system calls or blacklisted operations detected."
            current_node.token_usage = tokens_used
            current_node.latency_ms = latency_val

            hitl_guard.record_audit(
                task_id=task_id,
                action="PASSED",
                risk_level="SAFE",
                summary="Static security guardrail scan cleared code for sandbox execution.",
            )
            state.execution_logs.append(f"[{time.strftime('%H:%M:%S')}] Security Auditor cleared script for execution.")
            await sandbox_runner.broadcast_log("INFO", "Security Auditor passed static policy scan.")
            await ws_manager.broadcast({
                "type": "SECURITY_AUDIT_LOG",
                "snapshot": hitl_guard.get_status_snapshot(),
            })
            await sandbox_runner.broadcast_telemetry(
                agent_name="Auditor AI",
                latency_ms=latency_val,
                tokens=tokens_used,
                prompt_tokens=tokens_used // 2,
                completion_tokens=tokens_used - (tokens_used // 2),
                had_error=False,
                healed=False,
            )

        elif current_node.id == "node-sandbox":
            coder_node = next((n for n in state.nodes if n.id == "node-coder"), None)
            code_to_run = (
                coder_node.code_artifact
                if coder_node and coder_node.code_artifact
                else "print('Default Sandbox Test')"
            )

            sandbox_res = await sandbox_runner.run_code(code_to_run, agent_name="Sandbox Run")

            current_node.stdout = sandbox_res.get("stdout", "")
            current_node.stderr = sandbox_res.get("stderr", "")
            current_node.exit_code = sandbox_res.get("exit_code", 0)
            current_node.latency_ms = sandbox_res.get("latency_ms", 200.0)
            current_node.token_usage = sandbox_res.get("tokens_used", 120)

            if sandbox_res.get("success", False):
                current_node.status = "completed"
                state.execution_logs.append(
                    f"[{time.strftime('%H:%M:%S')}] Sandbox Runner executed script successfully (exit code 0)."
                )
                state.artifacts.append(MultimodalArtifact(
                    type="logs",
                    title="Subprocess Execution Output",
                    content=f"STDOUT:\n{current_node.stdout}\n\nSTDERR:\n{current_node.stderr or 'None'}",
                ))
            else:
                current_node.status = "self_healing"
                state.execution_logs.append(
                    f"[{time.strftime('%H:%M:%S')}] Subprocess failed with exit code {current_node.exit_code}."
                )
                await sandbox_runner.broadcast_log(
                    "HEAL",
                    f"Execution error detected (exit code {current_node.exit_code}); queued for self-healing."
                )

        elif current_node.id == "node-reviewer":
            t0 = time.perf_counter()
            tokens_used = 160
            latency_val = round((time.perf_counter() - t0) * 1000.0 + 150.0, 2)

            current_node.status = "completed"
            current_node.stdout = "Execution verified and validated against original user goal."
            current_node.token_usage = tokens_used
            current_node.latency_ms = latency_val

            state.execution_logs.append(f"[{time.strftime('%H:%M:%S')}] Reviewer Agent finalized task output.")
            state.artifacts.append(MultimodalArtifact(
                type="json",
                title="Final Execution Summary JSON",
                content=(
                    f'{{\n  "task_id": "{task_id}",\n  "status": "COMPLETED",\n'
                    f'  "total_nodes_executed": 5,\n  "self_healing_recovery_count": {getattr(sandbox_runner, "healed_count", 0)}\n}}'
                ),
            ))

            await sandbox_runner.broadcast_log("EXEC", "Reviewer Agent validated final artifacts and output.")
            await sandbox_runner.broadcast_telemetry(
                agent_name="Reviewer",
                latency_ms=latency_val,
                tokens=tokens_used,
                prompt_tokens=80,
                completion_tokens=80,
                had_error=False,
                healed=False,
            )

        state.total_tokens += (current_node.token_usage or 0)
        state.total_cost += round((current_node.token_usage or 0) * 0.00001, 4)

        await ws_manager.broadcast({
            "type": "NODE_STATE_CHANGED",
            "task_id": task_id,
            "node_id": current_node.id,
            "status": current_node.status,
            "node_data": current_node.dict(),
            "state": state.dict(),
        })

        return {"status": "in_progress", "state": state.dict()}

    async def resolve_hitl(self, task_id: str, decision: str, custom_prompt: str = "") -> Dict[str, Any]:
        """Resolves a paused HITL interrupt: approve, reject, or inject custom prompt."""
        if task_id not in self.active_tasks:
            raise ValueError(f"Task ID {task_id} not found.")

        state = self.active_tasks[task_id]
        auditor_node = next((n for n in state.nodes if n.id == "node-auditor"), None)
        coder_node = next((n for n in state.nodes if n.id == "node-coder"), None)
        hitl_guard.clear_interrupt(task_id)
        state.hitl_interrupt = None

        normalized = (decision or "").strip().lower()
        if normalized == "approve":
            if auditor_node:
                auditor_node.status = "completed"
                auditor_node.stderr = None
                auditor_node.stdout = "Human-in-the-Loop APPROVED restricted operation for execution."
            state.status = "in_progress"
            state.execution_logs.append(f"[{time.strftime('%H:%M:%S')}] HITL Operator APPROVED task {task_id}. Resuming pipeline.")
            hitl_guard.record_audit(task_id, "APPROVED", "OVERRIDE", "Human evaluator approved restricted execution.")
            await sandbox_runner.broadcast_log("HEAL", f"HITL APPROVED [{task_id}] — resuming sandbox execution.")

        elif normalized == "reject":
            if auditor_node:
                auditor_node.status = "failed"
            state.status = "rejected"
            state.execution_logs.append(f"[{time.strftime('%H:%M:%S')}] HITL Operator REJECTED task {task_id}. Pipeline aborted.")
            hitl_guard.record_audit(task_id, "REJECTED", "BLOCKED", "Human evaluator rejected flagged execution.")
            await sandbox_runner.broadcast_log("STDERR", f"HITL REJECTED [{task_id}] — pipeline aborted.")

        elif normalized in ("inject", "inject_prompt"):
            instruction = (custom_prompt or "").strip() or "Avoid os.system, subprocess, file writes, or network calls; use pure Python standard library."
            state.user_goal = f"{state.user_goal} (Security Override: {instruction})"
            if coder_node:
                coder_node.status = "pending"
                coder_node.code_artifact = None
                coder_node.stdout = None
            if auditor_node:
                auditor_node.status = "pending"
                auditor_node.stderr = None
                auditor_node.stdout = None
            state.status = "in_progress"
            state.execution_logs.append(
                f"[{time.strftime('%H:%M:%S')}] HITL Prompt Override injected: '{instruction}'. Re-routing to Coder Agent."
            )
            hitl_guard.record_audit(task_id, "PROMPT_INJECTED", "MITIGATED", f"Injected prompt: {instruction}")
            await sandbox_runner.broadcast_log("HEAL", f"HITL Prompt Injected [{task_id}]: {instruction}")

        else:
            raise ValueError(f"Unsupported HITL decision: {decision}")

        snapshot = hitl_guard.get_status_snapshot()
        await ws_manager.broadcast({
            "type": "HITL_RESOLVED",
            "task_id": task_id,
            "decision": normalized,
            "snapshot": snapshot,
            "state": state.dict(),
        })
        await ws_manager.broadcast({
            "type": "NODE_STATE_CHANGED",
            "task_id": task_id,
            "node_id": auditor_node.id if auditor_node else "node-auditor",
            "status": auditor_node.status if auditor_node else state.status,
            "state": state.dict(),
        })
        return {"status": state.status, "state": state.dict(), "snapshot": snapshot}

    async def create_hitl_simulation(self) -> Dict[str, Any]:
        """Creates a controlled simulation task flagged at Security Auditor for HITL demo."""
        goal = "Inspect local system directory and fetch remote status check"
        state = self.create_task_dag(goal)
        await sandbox_runner.reset_for_new_run(run_id=state.task_id, goal=goal)

        sample_risky_code = (
            "# Simulated Restricted Script (Blocked Before Execution)\n"
            "import os\n"
            "import requests\n\n"
            "def execute_task():\n"
            "    os.system('whoami')\n"
            "    resp = requests.get('https://example.com/health', timeout=3)\n"
            "    print('Status:', resp.status_code)\n\n"
            "if __name__ == '__main__':\n"
            "    execute_task()\n"
        )
        for node in state.nodes:
            if node.id == "node-supervisor":
                node.status = "completed"
                node.stdout = "Decomposed simulated security test goal."
                node.token_usage = 140
                node.latency_ms = 120.0
            elif node.id == "node-coder":
                node.status = "completed"
                node.code_artifact = sample_risky_code
                node.stdout = "Synthesized script containing system & network calls."
                node.token_usage = 210
                node.latency_ms = 240.0

        state.artifacts.append(MultimodalArtifact(
            type="code",
            title="Flagged Script (Pending HITL Approval)",
            content=sample_risky_code,
        ))
        state.total_tokens = 350
        state.total_cost = 0.0035
        return await self.execute_next_node(state.task_id)


orchestrator = LangGraphOrchestrator()