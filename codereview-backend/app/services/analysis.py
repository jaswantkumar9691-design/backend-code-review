import os
import tempfile

from app.services import pylint_service, bandit_service, radon_service, ai_service


def _compute_overall_score(pylint_score: float | None, bandit_issue_count: int, ai_score: int | None) -> float:
    base = (pylint_score * 10) if pylint_score is not None else 70.0
    bandit_penalty = min(30.0, bandit_issue_count * 5.0)
    static_score = max(0.0, base - bandit_penalty)

    if ai_score is not None:
        return round((static_score + ai_score) / 2, 1)
    return round(static_score, 1)


def analyze_source(source_code: str, filename: str = "submission.py") -> dict:
    """
    Runs the full pipeline (Pylint, Bandit, Radon, then optionally AI) on a
    single Python source string and returns everything needed to populate
    a Review row + its ReviewFinding rows.

    Never raises: each stage is independently fault-tolerant, so a failure
    in one tool (e.g. a syntax error breaking pylint) still lets the other
    stages run and produces a usable, if partial, result.
    """
    return analyze_submission([(filename, source_code)])


def analyze_submission(files: list[tuple[str, str]]) -> dict:
    """
    Same pipeline as analyze_source, but for one or more files at once
    (the multi-file upload case). Pylint/Bandit run per file; Radon metrics
    are aggregated across files; a single AI review runs over the combined
    source. `files` is a list of (filename, code) tuples.
    """
    findings: list[dict] = []
    pylint_scores: list[float] = []
    bandit_count = 0
    radon_totals = {"maintainability_index": [], "avg_cyclomatic_complexity": [],
                     "total_lines": 0, "function_count": 0, "class_count": 0}

    combined_source_parts = []

    for filename, code in files:
        combined_source_parts.append(f"# ===== {filename} =====\n{code}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            safe_name = filename if filename.endswith(".py") else f"{filename}.py"
            file_path = os.path.join(tmp_dir, os.path.basename(safe_name) or "submission.py")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)

            pylint_result = pylint_service.run_pylint(file_path)
            bandit_result = bandit_service.run_bandit(file_path)

        radon_result = radon_service.run_radon(code)

        findings.extend(pylint_result["findings"])
        findings.extend(bandit_result["findings"])
        bandit_count += len(bandit_result["findings"])
        if pylint_result["score"] is not None:
            pylint_scores.append(pylint_result["score"])

        if radon_result["maintainability_index"] is not None:
            radon_totals["maintainability_index"].append(radon_result["maintainability_index"])
        if radon_result["avg_cyclomatic_complexity"]:
            radon_totals["avg_cyclomatic_complexity"].append(radon_result["avg_cyclomatic_complexity"])
        radon_totals["total_lines"] += radon_result["total_lines"] or 0
        radon_totals["function_count"] += radon_result["function_count"] or 0
        radon_totals["class_count"] += radon_result["class_count"] or 0

    combined_source = "\n\n".join(combined_source_parts)
    avg_pylint_score = round(sum(pylint_scores) / len(pylint_scores), 2) if pylint_scores else None
    avg_mi = round(sum(radon_totals["maintainability_index"]) / len(radon_totals["maintainability_index"]), 2) \
        if radon_totals["maintainability_index"] else None
    avg_cc = round(sum(radon_totals["avg_cyclomatic_complexity"]) / len(radon_totals["avg_cyclomatic_complexity"]), 2) \
        if radon_totals["avg_cyclomatic_complexity"] else 0.0

    static_summary = {
        "pylint_score_out_of_10": avg_pylint_score,
        "pylint_issue_count": sum(1 for f in findings if f["source"] == "PYLINT"),
        "bandit_issue_count": bandit_count,
        "maintainability_index": avg_mi,
        "avg_cyclomatic_complexity": avg_cc,
        "total_lines": radon_totals["total_lines"],
        "function_count": radon_totals["function_count"],
        "class_count": radon_totals["class_count"],
    }

    ai_result = ai_service.run_ai_review(combined_source, static_summary)
    ai_summary = None
    ai_available = "no"
    ai_score = None

    if ai_result and "_error" not in ai_result:
        ai_available = "yes"
        ai_summary = ai_result.get("summary")
        ai_score = ai_result.get("quality_score")
        for category in (
            "bugs", "security_issues", "code_smells", "performance_improvements",
            "best_practices", "suggested_refactoring", "naming_suggestions",
        ):
            for item in ai_result.get(category, []) or []:
                findings.append({
                    "source": "AI",
                    "severity": "high" if category in ("bugs", "security_issues") else "info",
                    "message": item,
                    "file_name": None,
                    "line_number": None,
                    "rule_id": category,
                })
    elif ai_result and "_error" in ai_result:
        ai_summary = f"AI review failed: {ai_result['_error']}"

    overall_score = _compute_overall_score(avg_pylint_score, bandit_count, ai_score)

    return {
        "quality_score": overall_score,
        "pylint_score": avg_pylint_score,
        "bandit_issue_count": bandit_count,
        "ai_summary": ai_summary,
        "ai_available": ai_available,
        "findings": findings,
        "combined_source": combined_source,
        "maintainability_index": avg_mi,
        "avg_cyclomatic_complexity": avg_cc,
        "total_lines": radon_totals["total_lines"],
        "function_count": radon_totals["function_count"],
        "class_count": radon_totals["class_count"],
    }
