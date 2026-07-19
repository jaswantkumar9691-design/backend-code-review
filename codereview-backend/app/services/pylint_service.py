import json
import subprocess
import sys


# Weight per pylint message category, used to compute a 0-10 score the
# same way pylint's own default formula roughly works, without depending
# on parsing pylint's human-readable "Your code has been rated..." text
# (which has changed format across versions and is brittle to parse).
_CATEGORY_WEIGHT = {"fatal": 5.0, "error": 2.0, "warning": 0.5, "refactor": 0.3, "convention": 0.1}


def run_pylint(file_path: str) -> dict:
    """
    Runs pylint on a single Python file and returns:
      { "score": float (0-10), "findings": [ {severity, message, line_number, rule_id}, ... ] }
    Never raises — a pylint crash or non-zero exit (which is normal; pylint
    exits non-zero whenever it finds issues) is handled gracefully.
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pylint", "--output-format=json", "--disable=C0114,C0116", file_path],
            capture_output=True,
            text=True,
            timeout=60,
        )
        raw = result.stdout.strip()
        messages = json.loads(raw) if raw else []
    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return {"score": None, "findings": []}

    findings = []
    penalty = 0.0
    for msg in messages:
        category = msg.get("type", "warning")
        penalty += _CATEGORY_WEIGHT.get(category, 0.3)
        findings.append({
            "source": "PYLINT",
            "severity": category,
            "message": msg.get("message", ""),
            "file_name": msg.get("path"),
            "line_number": msg.get("line"),
            "rule_id": msg.get("symbol") or msg.get("message-id"),
        })

    score = max(0.0, 10.0 - penalty)
    return {"score": round(score, 2), "findings": findings}
