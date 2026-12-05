import asyncio
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional

try:
    from app.websocket_manager import ws_manager
except Exception:
    ws_manager = None


class SandboxRunner:
    """
    Isolated Python Subprocess Sandbox Runner:
    - Runs generated code in an isolated Python subprocess
    - Measures latency in milliseconds (ms)
    - Captures stdout/stderr line-by-line
    - Broadcasts live logs and telemetry via WebSocket
    """

    def __init__(self):
        self.error_count: int = 0
        self.healed_count: int = 0
        self.total_tokens: int = 0
        self.total_cost: float = 0.0
        self.run_id: Optional[str] = None
        self.telemetry_history: List[Dict[str, Any]] = []
        self._recent_logs: List[tuple] = []

    async def _broadcast(self, payload: Dict[str, Any]):
        if not ws_manager:
            return
        try:
            if hasattr(ws_manager, "broadcast"):
                await ws_manager.broadcast(payload)
        except Exception:
            pass

    async def reset_for_new_run(self, run_id: str, goal: str = ""):
        """Resets counters for a new task run."""
        self.run_id = run_id
        self.error_count = 0
        self.healed_count = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        self.telemetry_history = []
        self._recent_logs = []

        await self._broadcast({
            "type": "RUN_RESET",
            "run_id": run_id,
            "goal": goal,
            "data": {
                "run_id": run_id,
                "goal": goal,
                "total_tokens": 0,
                "cost_usd": 0.0,
                "avg_latency_ms": 0,
                "error_count": 0,
                "healed_count": 0,
            },
        })
        await self.broadcast_log("INFO", f"New run started [{run_id}]")

    async def broadcast_log(self, log_type: str, message: str):
        """Sends clean, non-duplicate real-time logs to Dashboard 2 Terminal."""
        clean_msg = (message or "").strip()
        if not clean_msg:
            return

        now = time.perf_counter()
        self._recent_logs = [
            (t, lt, msg) for (t, lt, msg) in self._recent_logs if (now - t) < 1.0
        ]
        if any(lt == log_type and msg == clean_msg for (_, lt, msg) in self._recent_logs):
            return
        self._recent_logs.append((now, log_type, clean_msg))

        timestamp = time.strftime("%H:%M:%S")
        entry = {
            "id": f"{time.time()}-{time.perf_counter_ns()}",
            "run_id": self.run_id,
            "time": timestamp,
            "type": log_type,
            "text": clean_msg,
        }

        await self._broadcast({
            "type": "TERMINAL_STREAM",
            "data": entry,
            "log": entry,
        })
        print(f"[{timestamp}] [{log_type}] {clean_msg}")

    async def broadcast_telemetry(
        self,
        agent_name: str,
        latency_ms: float,
        tokens: int,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        had_error: bool = False,
        healed: bool = False,
    ):
        """Sends latency, token, and cost metrics to Dashboard 2."""
        if had_error:
            self.error_count += 1
        if healed:
            self.healed_count += 1

        safe_tokens = max(int(tokens or 0), 0)
        safe_prompt = max(int(prompt_tokens or 0), 0)
        safe_completion = max(int(completion_tokens or 0), 0)
        if safe_prompt == 0 and safe_completion == 0 and safe_tokens > 0:
            safe_prompt = safe_tokens // 2
            safe_completion = safe_tokens - safe_prompt

        self.total_tokens += safe_tokens
        step_cost = (safe_tokens / 1000.0) * 0.002
        self.total_cost += step_cost

        avg_latency = (
            round(
                sum(item["latency_ms"] for item in self.telemetry_history)
                / max(len(self.telemetry_history), 1),
                2,
            )
            if self.telemetry_history
            else round(float(latency_ms or 0.0), 2)
        )

        point = {
            "step": len(self.telemetry_history) + 1,
            "run_id": self.run_id,
            "agent": agent_name,
            "agent_name": agent_name,
            "latency_ms": round(float(latency_ms or 0.0), 2),
            "avg_latency_ms": avg_latency,
            "step_tokens": safe_tokens,
            "tokens": safe_tokens,
            "prompt_tokens": safe_prompt,
            "completion_tokens": safe_completion,
            "total_tokens": self.total_tokens,
            "cost_usd": round(self.total_cost, 6),
            "total_cost": round(self.total_cost, 6),
            "total_errors": self.error_count,
            "error_count": self.error_count,
            "self_healed_count": self.healed_count,
            "healed_count": self.healed_count,
        }
        self.telemetry_history.append(point)
        point["avg_latency_ms"] = round(
            sum(item["latency_ms"] for item in self.telemetry_history)
            / len(self.telemetry_history),
            2,
        )

        await self._broadcast({
            "type": "TELEMETRY_UPDATE",
            "data": point,
            "telemetry": point,
            "history": self.telemetry_history,
        })

    async def run_code(self, code_str: str, agent_name: str = "Sandbox Runner") -> Dict[str, Any]:
        """Executes Python code in an isolated subprocess and streams output."""
        start_time = time.perf_counter()
        await self.broadcast_log("INFO", f"Spawning isolated sandbox runner for {agent_name}...")

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()

        def _enqueue(kind: str, text: Optional[str]) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, (kind, text))

        def _stream_pipe(pipe, kind: str) -> None:
            try:
                for raw_line in iter(pipe.readline, ""):
                    clean = raw_line.rstrip("\r\n")
                    if clean:
                        _enqueue(kind, clean)
            finally:
                pipe.close()
                _enqueue(f"{kind}_DONE", None)

        process = subprocess.Popen(
            [sys.executable, "-c", code_str],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

        t_out = threading.Thread(target=_stream_pipe, args=(process.stdout, "EXEC"), daemon=True)
        t_err = threading.Thread(target=_stream_pipe, args=(process.stderr, "STDERR"), daemon=True)
        t_out.start()
        t_err.start()

        stdout_lines: List[str] = []
        stderr_lines: List[str] = []
        done_streams = 0

        while done_streams < 2:
            kind, text = await queue.get()
            if kind in ("EXEC_DONE", "STDERR_DONE"):
                done_streams += 1
            elif kind == "EXEC" and text is not None:
                stdout_lines.append(text)
                await self.broadcast_log("EXEC", text)
            elif kind == "STDERR" and text is not None:
                stderr_lines.append(text)
                await self.broadcast_log("STDERR", text)

        returncode = await asyncio.to_thread(process.wait)
        latency_ms = (time.perf_counter() - start_time) * 1000.0

        output_text = "\n".join(stdout_lines + stderr_lines)
        prompt_tokens = max(10, len(code_str) // 4)
        completion_tokens = max(10, len(output_text) // 4)
        tokens_used = prompt_tokens + completion_tokens

        failed = returncode != 0
        if failed:
            await self.broadcast_log("STDERR", f"Subprocess exited with code {returncode}")
        else:
            await self.broadcast_log("INFO", f"Subprocess finished cleanly in {round(latency_ms, 1)}ms")

        await self.broadcast_telemetry(
            agent_name=agent_name,
            latency_ms=latency_ms,
            tokens=tokens_used,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            had_error=failed,
            healed=False,
        )

        return {
            "success": not failed,
            "stdout": "\n".join(stdout_lines),
            "stderr": "\n".join(stderr_lines),
            "latency_ms": round(latency_ms, 2),
            "tokens_used": tokens_used,
            "exit_code": returncode,
        }


sandbox_runner = SandboxRunner()
runner = sandbox_runner
