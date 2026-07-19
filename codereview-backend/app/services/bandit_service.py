import json
import subprocess
import sys


def run_bandit(file_path: str) -> dict:
    """
    Runs Bandit (security static analysis) on a single Python file.
    Returns { "findings": [ {severity, message, line_number, rule_id}, ... ] }
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "bandit", "-f", "json", "-q", file_path],
            capture_output=True,
            text=True,
            timeout=60,
        )
        raw = result.stdout.strip()
        data = json.loads(raw) if raw else {}
    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return {"findings": []}

    findings = []
    for issue in data.get("results", []):
        findings.append({
            "source": "BANDIT",
            "severity": issue.get("issue_severity", "MEDIUM").lower(),
            "message": issue.get("issue_text", ""),
            "file_name": issue.get("filename"),
            "line_number": issue.get("line_number"),
            "rule_id": issue.get("test_id"),
        })

    return {"findings": findings}
