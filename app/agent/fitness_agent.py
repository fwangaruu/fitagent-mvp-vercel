"""Optional natural-language layer. Core reports do not require an LLM."""
import os


def answer_question(question, report_context, workout_context=None):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured. Reports work without AI chat.")
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("Install the optional OpenAI package to enable chat.") from exc

    client = OpenAI(api_key=api_key)
    context = {
        "reports": report_context,
        "recent_workouts": workout_context or []
    }
    response = client.responses.create(
        model=os.getenv("FITAGENT_OPENAI_MODEL", "gpt-4.1-mini"),
        instructions=(
            "You are Fitagent, a careful fitness analysis assistant. "
            "Use only the supplied user context for claims about this user's training. "
            "Do not invent metrics, diagnoses, body-fat estimates, or medical advice. "
            "Distinguish recorded facts from estimates. Give practical, concise guidance. "
            "If the context does not answer the question, say what information is missing."
        ),
        input=f"User question: {question}\n\nUser fitness context:\n{context}"
    )
    return response.output_text
