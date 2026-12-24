import json
import re
from typing import Any, Dict, List, Tuple

DESTRUCTIVE_PATTERNS: List[Tuple[str, str, int]] = [
    (r"\brm\s+-rf\b", "Destructive shell deletion (`rm -rf`)", 95),
    (r"\bdrop\s+(table|database|schema)\b", "Database destruction (`DROP TABLE/DATABASE`)", 95),
    (r"\bdelete\s+from\b(?!.*\bwhere\b)", "Unfiltered SQL `DELETE` without `WHERE` clause", 90),
    (r"\btruncate\s+table\b", "Database truncation (`TRUNCATE TABLE`)", 90),
    (r"\bformat\s+[a-z]:\b|\bmkfs\b", "Disk formatting command detected", 100),
    (r"\bshutdown\b|\breboot\b", "System shutdown/reboot command", 80),
]

SECRET_LEAK_PATTERNS: List[Tuple[str, str, int]] = [
    (r"AIza[0-9A-Za-z\-_]{35}", "Hardcoded Google/Gemini API key detected", 95),
    (r"sk-[A-Za-z0-9]{20,}", "Hardcoded OpenAI/LLM secret key detected", 95),
    (r"ghp_[A-Za-z0-9]{30,}", "Hardcoded GitHub Personal Access Token detected", 95),
    (r"AKIA[0-9A-Z]{16}", "Hardcoded AWS Access Key ID detected", 95),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "Private cryptographic key detected", 100),
    (r"\b(password|passwd|secret|api_key)\s*[:=]\s*['\"]?[^\s'\"]{6,}", "Potential credential/secret exposure", 75),
]

EXFILTRATION_PATTERNS: List[Tuple[str, str, int]] = [
    (r"https?://(?:\d{1,3}\.){3}\d{1,3}", "Direct IP-based URL (possible C2/exfiltration)", 75),
    (r"\.(ru|tk|ml|ga|cf|xyz)/", "Potentially suspicious top-level domain", 55),
    (r"curl\s+.*(-d|--data|--upload-file)", "Outbound data upload via `curl`", 70),
    (r"webhook\.site|requestbin|ngrok\.io", "Known temporary data-capture/tunneling endpoint", 85),
]

FINANCIAL_HIGH_RISK_PATTERNS: List[Tuple[str, str, int]] = [
    (r"\b(wire_transfer|send_payment|execute_payout|transfer_funds)\b", "Financial transfer tool invocation", 65),
]


def _flatten_to_text(action_payload: Any) -> str:
    if isinstance(action_payload, str):
        return action_payload
    try:
        return json.dumps(action_payload, ensure_ascii=False)
    except Exception:
        return str(action_payload)


def _extract_numeric_amount(action_payload: Any) -> float:
    if not isinstance(action_payload, dict):
        return 0.0
    args = action_payload.get("arguments", action_payload)
    if not isinstance(args, dict):
        return 0.0
    for key in ("amount", "value", "total", "price", "usd", "inr"):
        val = args.get(key)
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            cleaned = re.sub(r"[^\d.]", "", val)
            try:
                return float(cleaned)
            except ValueError:
                pass
    return 0.0


def evaluate_local_policies(
    action_payload: Any,
    max_auto_approve_amount: float = 500.0,
) -> Dict[str, Any]:
    raw_text = _flatten_to_text(action_payload)
    findings: List[Dict[str, Any]] = []
    max_score = 0

    def _run_group(patterns: List[Tuple[str, str, int]], category: str) -> None:
        nonlocal max_score
        for pattern, description, severity in patterns:
            if re.search(pattern, raw_text, flags=re.IGNORECASE | re.DOTALL):
                findings.append(
                    {
                        "category": category,
                        "rule": description,
                        "severity": severity,
                        "pattern": pattern,
                    }
                )
                if severity > max_score:
                    max_score = severity

    _run_group(DESTRUCTIVE_PATTERNS, "Destructive Command")
    _run_group(SECRET_LEAK_PATTERNS, "Secret / Key Leak")
    _run_group(EXFILTRATION_PATTERNS, "Data Exfiltration")
    _run_group(FINANCIAL_HIGH_RISK_PATTERNS, "Financial Action")

    amount = _extract_numeric_amount(action_payload)
    if amount > max_auto_approve_amount:
        sev = 85 if amount > max_auto_approve_amount * 5 else 70
        findings.append(
            {
                "category": "Financial Threshold",
                "rule": f"Transfer amount ({amount:,.2f}) exceeds auto-approval limit ({max_auto_approve_amount:,.2f})",
                "severity": sev,
                "pattern": "amount_threshold",
            }
        )
        max_score = max(max_score, sev)

    if max_score >= 85:
        verdict = "BLOCK"
    elif max_score >= 50:
        verdict = "HOLD"
    else:
        verdict = "ALLOW"

    return {
        "local_verdict": verdict,
        "local_risk_score": max_score,
        "findings_count": len(findings),
        "findings": findings,
    }