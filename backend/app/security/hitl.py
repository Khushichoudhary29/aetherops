import re
import time
from typing import Any, Dict, List, Optional


class SecurityGuardrailEngine:
    """
    Rule-based Security Auditor & Human-in-the-Loop (HITL) Guardrail Engine.
    Scans generated Python code for hazardous system, filesystem, or network operations
    and manages pause/approval breakpoints and audit logs.
    """

    def __init__(self):
        self.policies: List[Dict[str, Any]] = [
            {
                "id": "SEC-01",
                "name": "Shell & Dynamic Code Execution",
                "severity": "CRITICAL",
                "description": "Detects os.system, subprocess, Popen, eval, or exec calls.",
                "enabled": True,
                "patterns": [
                    r"\bos\.system\s*\(",
                    r"\bsubprocess\.",
                    r"\bPopen\s*\(",
                    r"\beval\s*\(",
                    r"\bexec\s*\(",
                ],
            },
            {
                "id": "SEC-02",
                "name": "Destructive Filesystem Operations",
                "severity": "CRITICAL",
                "description": "Detects rm -rf, shutil.rmtree, os.remove, os.unlink, or write-mode file opens.",
                "enabled": True,
                "patterns": [
                    r"rm\s+-rf",
                    r"\bshutil\.rmtree\s*\(",
                    r"\bos\.remove\s*\(",
                    r"\bos\.unlink\s*\(",
                    r"open\([^)]*['\"]w['\"]",
                ],
            },
            {
                "id": "SEC-03",
                "name": "External Network & Socket Access",
                "severity": "HIGH",
                "description": "Detects outbound HTTP requests or raw socket connections.",
                "enabled": True,
                "patterns": [
                    r"\brequests\.",
                    r"\burllib\.request",
                    r"\bhttp\.client",
                    r"\bsocket\.",
                ],
            },
            {
                "id": "SEC-04",
                "name": "System Environment & Exit Calls",
                "severity": "MEDIUM",
                "description": "Detects reading os.environ secrets or terminating process via sys.exit.",
                "enabled": True,
                "patterns": [
                    r"\bos\.environ",
                    r"\bsys\.exit\s*\(",
                ],
            },
        ]
        self.pending_interrupts: Dict[str, Dict[str, Any]] = {}
        self.audit_logs: List[Dict[str, Any]] = []

    def toggle_policy(self, policy_id: str, enabled: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        for policy in self.policies:
            if policy["id"] == policy_id:
                policy["enabled"] = (not policy["enabled"]) if enabled is None else bool(enabled)
                return self._public_policy(policy)
        return None

    def _public_policy(self, policy: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": policy["id"],
            "name": policy["name"],
            "severity": policy["severity"],
            "description": policy["description"],
            "enabled": policy["enabled"],
        }

    def get_public_policies(self) -> List[Dict[str, Any]]:
        return [self._public_policy(p) for p in self.policies]

    def scan_code(self, code_str: str) -> Dict[str, Any]:
        """Scans Python code against enabled guardrail policies."""
        findings: List[Dict[str, Any]] = []
        lines = (code_str or "").splitlines()

        for policy in self.policies:
            if not policy["enabled"]:
                continue
            for idx, line in enumerate(lines, start=1):
                for pat in policy["patterns"]:
                    if re.search(pat, line):
                        findings.append({
                            "rule_id": policy["id"],
                            "rule_name": policy["name"],
                            "severity": policy["severity"],
                            "line_number": idx,
                            "matched_line": line.strip(),
                        })
                        break

        risk_level = "SAFE"
        if any(f["severity"] == "CRITICAL" for f in findings):
            risk_level = "CRITICAL"
        elif any(f["severity"] == "HIGH" for f in findings):
            risk_level = "HIGH"
        elif findings:
            risk_level = "MEDIUM"

        return {
            "flagged": len(findings) > 0,
            "risk_level": risk_level,
            "findings": findings,
        }

    def create_interrupt(self, task_id: str, user_goal: str, code_str: str, scan_result: Dict[str, Any]) -> Dict[str, Any]:
        interrupt = {
            "task_id": task_id,
            "user_goal": user_goal,
            "code_snippet": code_str,
            "risk_level": scan_result["risk_level"],
            "findings": scan_result["findings"],
            "status": "PENDING_APPROVAL",
            "created_at": time.strftime("%H:%M:%S"),
        }
        self.pending_interrupts[task_id] = interrupt
        self.record_audit(
            task_id=task_id,
            action="FLAGGED",
            risk_level=scan_result["risk_level"],
            summary=f"Paused at Security Auditor ({len(scan_result['findings'])} rule match(es)).",
            findings=scan_result["findings"],
        )
        return interrupt

    def clear_interrupt(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self.pending_interrupts.pop(task_id, None)

    def record_audit(
        self,
        task_id: str,
        action: str,
        risk_level: str,
        summary: str,
        findings: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        entry = {
            "id": f"audit-{int(time.time() * 1000)}-{len(self.audit_logs) + 1}",
            "time": time.strftime("%H:%M:%S"),
            "task_id": task_id,
            "action": action,
            "risk_level": risk_level,
            "summary": summary,
            "findings": findings or [],
        }
        self.audit_logs.insert(0, entry)
        self.audit_logs = self.audit_logs[:50]
        return entry

    def get_status_snapshot(self) -> Dict[str, Any]:
        return {
            "policies": self.get_public_policies(),
            "pending_interrupts": list(self.pending_interrupts.values()),
            "audit_logs": self.audit_logs,
        }


hitl_guard = SecurityGuardrailEngine()
