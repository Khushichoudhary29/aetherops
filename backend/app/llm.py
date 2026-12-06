import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List
from dotenv import load_dotenv

# Auto-detect and load .env file from backend or root folder
base_dir = Path(__file__).resolve().parent       # backend/app
backend_dir = base_dir.parent                   # backend
root_dir = backend_dir.parent                   # aetherops

load_dotenv(backend_dir / ".env")
load_dotenv(root_dir / ".env")
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY", "").strip()

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    genai = None
    GEMINI_AVAILABLE = False

CANDIDATE_MODELS: List[str] = [
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-2.5-flash-lite",
]

if api_key and GEMINI_AVAILABLE:
    try:
        genai.configure(api_key=api_key)
        print(f"[GEMINI] Key found: {api_key[:6]}... Ready with models: {CANDIDATE_MODELS}")
    except Exception as e:
        print(f"[GEMINI INIT ERROR]: {e}")
else:
    print("[GEMINI WARNING] GEMINI_API_KEY not found in .env. Using fallback.")


def _clean_code(raw_text: str) -> str:
    """Strip markdown code fences if the model wraps Python code."""
    text = (raw_text or "").strip()
    if "```python" in text:
        text = text.split("```python", 1)[1].split("```", 1)[0]
    elif "```py" in text:
        text = text.split("```py", 1)[1].split("```", 1)[0]
    elif "```" in text:
        text = text.split("```", 1)[1].split("```", 1)[0]
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text).strip()
    return text.strip()


def _call_gemini(prompt: str):
    """Try candidate Gemini models in order and return (response_text, model_name, token_count)."""
    if not (api_key and GEMINI_AVAILABLE):
        return None, None, 0

    last_err = None
    for model_name in CANDIDATE_MODELS:
        try:
            active_model = genai.GenerativeModel(model_name)
            response = active_model.generate_content(prompt)
            text = (getattr(response, "text", "") or "").strip()
            if not text:
                continue
            usage = getattr(response, "usage_metadata", None)
            total_tokens = int(getattr(usage, "total_token_count", 0) or 0)
            return text, model_name, total_tokens
        except Exception as exc:
            last_err = exc
            continue

    if last_err:
        print(f"[GEMINI ERROR]: {last_err}")
    return None, None, 0


def generate_task_dag(goal_prompt: str, *args, **kwargs) -> List[str]:
    """Decomposes user goal into 5 subtasks."""
    prompt = (
        "You are a Supervisor AI. Decompose this goal into exactly 5 short sequential tasks:\n"
        f'Goal: "{goal_prompt}"\n\n'
        "Return ONLY 5 lines, one task per line. No extra markdown or numbering."
    )
    text, _, _ = _call_gemini(prompt)
    if text:
        lines = [l.strip().lstrip("-*12345. ") for l in text.splitlines() if l.strip()]
        if len(lines) >= 3:
            return lines[:5]

    return [
        f"Parse inputs for: {goal_prompt[:30]}",
        "Synthesize Python solution script",
        "Run security & policy scan",
        "Execute code in isolated sandbox",
        "Verify results & package outputs",
    ]


def _smart_fallback_code(goal_prompt: str) -> str:
    """Goal-aware fallback script when Gemini API is offline or unavailable."""
    lower = goal_prompt.lower()
    if "fibonacci" in lower:
        body = (
            "    n = 15\n"
            "    seq = [0, 1]\n"
            "    for _ in range(2, n):\n"
            "        seq.append(seq[-1] + seq[-2])\n"
            "    print(f'First {n} Fibonacci numbers: {seq[:n]}')\n"
            "    print(f'Sum of sequence: {sum(seq[:n])}')"
        )
    elif "prime" in lower:
        body = (
            "    primes = [x for x in range(2, 51) if all(x % d != 0 for d in range(2, int(x**0.5) + 1))]\n"
            "    print(f'Primes up to 50 ({len(primes)} found): {primes}')\n"
            "    print(f'Sum of primes: {sum(primes)}')"
        )
    elif "factorial" in lower:
        body = (
            "    import math\n"
            "    results = {i: math.factorial(i) for i in range(1, 11)}\n"
            "    for k, v in results.items():\n"
            "        print(f'{k}! = {v}')"
        )
    elif "sort" in lower or "employee" in lower or "salary" in lower:
        body = (
            "    records = [\n"
            "        {'name': 'Asha', 'value': 92000},\n"
            "        {'name': 'Rohan', 'value': 78000},\n"
            "        {'name': 'Meera', 'value': 105000},\n"
            "        {'name': 'Kabir', 'value': 84000},\n"
            "    ]\n"
            "    ranked = sorted(records, key=lambda r: r['value'], reverse=True)\n"
            "    print('Sorted Top Records:', ranked[:3])"
        )
    else:
        body = (
            f"    goal_text = {goal_prompt!r}\n"
            "    words = [w.strip('.,!?') for w in goal_text.split() if w.strip()]\n"
            "    print('Processing goal:', goal_text)\n"
            "    print('Token count:', len(words), '| Keywords:', words[:6])"
        )

    return (
        f"# Generated by AetherOps Coder Agent (Offline Fallback)\n"
        f"# Goal: {goal_prompt}\n\n"
        f"def execute_task():\n"
        f"    print('AetherOps Subprocess Sandbox Initialized')\n"
        f"{body}\n"
        f"    return 'SUCCESS'\n\n"
        f"if __name__ == '__main__':\n"
        f"    execute_task()\n"
    )


def generate_code_with_llm(goal_prompt: str, *args, **kwargs) -> Dict[str, Any]:
    """Generates custom Python code for the user prompt using Gemini."""
    start = time.perf_counter()
    prompt = (
        "Write a complete, runnable, self-contained Python 3 script using ONLY the Python standard library "
        f'that accomplishes this user goal:\n"{goal_prompt}"\n\n'
        "Rules:\n"
        "1. Define a main function `def execute_task():` containing the core logic.\n"
        "2. Print clear outputs with print() statements so terminal logs show the calculation results.\n"
        "3. Call `execute_task()` inside `if __name__ == '__main__':`.\n"
        "4. Return ONLY pure Python code with no explanations or markdown backticks."
    )

    text, used_model, total_tokens = _call_gemini(prompt)
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    if text and used_model:
        cleaned = _clean_code(text)
        header = f"# Generated by Google Gemini ({used_model})\n# Goal: {goal_prompt}\n\n"
        full_code = header + cleaned + "\n"
        est_tokens = total_tokens or max(140, (len(prompt) + len(cleaned)) // 4)
        print(f"[GEMINI] Code generation SUCCESS via {used_model}!")
        return {
            "code": full_code,
            "tokens": est_tokens,
            "latency_ms": latency_ms,
            "model": used_model,
            "source": "google_gemini",
        }

    fallback_code = _smart_fallback_code(goal_prompt)
    return {
        "code": fallback_code,
        "tokens": max(150, len(fallback_code) // 4),
        "latency_ms": max(latency_ms, 210.0),
        "model": "local-fallback",
        "source": "fallback",
    }


# Export aliases so orchestrator never fails
synthesize_python_code = generate_code_with_llm
decompose_goal_with_llm = generate_task_dag
decompose_prompt_with_llm = generate_task_dag
