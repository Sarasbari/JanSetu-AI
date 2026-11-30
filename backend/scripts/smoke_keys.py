"""Smoke check for Groq, Gemini, and Langfuse credentials (prints status only, never secrets)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import settings


def main() -> None:
    keys = {
        "GROQ_API_KEY": bool(settings.groq_api_key.strip()),
        "GEMINI_API_KEY": bool(settings.gemini_api_key.strip()),
        "LANGFUSE_PUBLIC_KEY": bool(settings.langfuse_public_key.strip()),
        "LANGFUSE_SECRET_KEY": bool(settings.langfuse_secret_key.strip()),
    }
    for name, present in keys.items():
        print(f"{name}: {'SET' if present else 'MISSING'}")

    if not all(keys.values()):
        print("Add missing keys to .env and re-run to test live SDK calls.")
        return

    from groq import Groq
    from google import genai
    from langfuse import Langfuse

    groq_res = Groq(api_key=settings.groq_api_key).chat.completions.create(
        model=settings.groq_chat_model,
        messages=[{"role": "user", "content": "Reply with the word OK only."}],
        max_tokens=128,
    )
    print(f"Groq ({settings.groq_chat_model}):", (groq_res.choices[0].message.content or "").strip())

    with genai.Client(api_key=settings.gemini_api_key) as gem_client:
        gem_res = gem_client.models.generate_content(
            model="gemini-2.5-flash", contents="Reply OK"
        )
        print("Gemini:", (gem_res.text or "").strip())

    lf = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    print("Langfuse auth_check:", lf.auth_check())
    with lf.start_as_current_observation(name="jansetu-phase0-smoke", as_type="span"):
        trace_id = lf.get_current_trace_id()
    lf.flush()
    print("Langfuse: trace flushed", trace_id)


if __name__ == "__main__":
    main()
