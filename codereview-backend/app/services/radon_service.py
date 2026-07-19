from radon.complexity import cc_visit
from radon.metrics import mi_visit
from radon.raw import analyze


def run_radon(source_code: str) -> dict:
    """
    Computes complexity/maintainability metrics directly via radon's
    Python API (no subprocess needed — radon is a pure analysis library).
    Returns:
      {
        maintainability_index, avg_cyclomatic_complexity,
        total_lines, function_count, class_count
      }
    Never raises — a syntax error in the submitted code just yields zeros
    rather than crashing the whole review pipeline (Pylint will separately
    surface the syntax error as a finding).
    """
    try:
        raw = analyze(source_code)
        total_lines = raw.loc
    except Exception:
        total_lines = len(source_code.splitlines())

    try:
        mi = mi_visit(source_code, multi=True)
    except Exception:
        mi = None

    function_count = 0
    class_count = 0
    complexities = []
    try:
        blocks = cc_visit(source_code)
        for block in blocks:
            complexities.append(block.complexity)
            if block.__class__.__name__ == "Class":
                class_count += 1
            else:
                function_count += 1
    except Exception:
        pass

    avg_complexity = round(sum(complexities) / len(complexities), 2) if complexities else 0.0

    return {
        "maintainability_index": round(mi, 2) if mi is not None else None,
        "avg_cyclomatic_complexity": avg_complexity,
        "total_lines": total_lines,
        "function_count": function_count,
        "class_count": class_count,
    }
