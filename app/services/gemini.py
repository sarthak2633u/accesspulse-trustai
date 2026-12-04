import os
from google import genai


def is_configured() -> bool:
    """Return True when a non-placeholder Gemini API key is set."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(key) and key != "your_gemini_api_key_here"


def get_client():
    """Create a Google GenAI client if GEMINI_API_KEY is configured."""
    if not is_configured():
        return None
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())


def ask_gemini(prompt: str, model: str | None = None) -> str:
    """Send a prompt to Gemini and return the response text."""
    client = get_client()
    if client is None:
        raise RuntimeError(
            "Gemini is not configured. Copy .env.example to .env and add your GEMINI_API_KEY."
        )
    selected_model = model or os.getenv("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite")
    response = client.models.generate_content(model=selected_model, contents=prompt)
    return response.text or "Gemini returned an empty response."
