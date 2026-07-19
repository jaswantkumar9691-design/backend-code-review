import json

from app.config import settings

SYSTEM_PROMPT = """You are an experienced Senior Software Engineer performing a code review.
Review the submitted code and the static-analysis summary provided, then respond with a
JSON object with EXACTLY these keys:

- "summary": string, 2-4 sentence overview of the code's quality
- "bugs": array of strings, potential bugs found
- "security_issues": array of strings
- "code_smells": array of strings
- "performance_improvements": array of strings
- "best_practices": array of strings
- "suggested_refactoring": array of strings
- "naming_suggestions": array of strings
- "quality_score": integer 0-100, your own overall rating

Return ONLY the JSON object, no other text, no markdown code fences."""


def is_configured() -> bool:
    return bool(settings.OPENAI_API_KEY)


def run_ai_review(source_code: str, static_summary: dict) -> dict | None:
    """
    Calls the OpenAI API for a structured review. Returns the parsed dict,
    or None if AI review isn't configured or the call fails for any reason
    — callers must treat a None return as "AI review unavailable" and
    continue showing the static-analysis results, never as a hard failure.
    """
    if not is_configured():
        return None

    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)

        user_content = (
            f"Static analysis summary (Pylint/Bandit/Radon):\n"
            f"{json.dumps(static_summary, indent=2)}\n\n"
            f"Source code:\n```\n{source_code[:12000]}\n```"
        )

        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except Exception as e:
        # Any failure (bad key, rate limit, network, malformed JSON) degrades
        # gracefully — static analysis results are still returned to the user.
        return {"_error": str(e)}
