import os
import re
from typing import Any
from app.services.gemini import ask_gemini


def classify(question: str) -> tuple[str, str, str]:
    """Classify request complexity and select an appropriate Gemini model tier."""
    patterns = (
        r"\b(architecture|debug|prove|derive|compare|design|analy[sz]e|"
        r"step[- ]by[- ]step|multi[- ]step|strategy|implement|optimi[sz]e|"
        r"algorithm|research|trade[- ]off|route|plan|wheelchair|detour|avoid)\b"
    )
    complex_task = len(question) > 220 or bool(re.search(patterns, question, re.I))
    if complex_task:
        return (
            "complex",
            os.getenv("GEMINI_STRONG_MODEL", "gemini-3.5-flash"),
            "The request requires multi-step route or accessibility reasoning.",
        )
    return (
        "simple",
        os.getenv("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite"),
        "The request is suitable for a fast lightweight model.",
    )


def _format_reports(reports: list[dict[str, Any]] | None) -> str:
    """Format AccessPulse barrier reports as concise context for Gemini."""
    if not reports:
        return "No live barrier reports were supplied."
    lines = []
    for r in reports[:25]:
        status = "RESOLVED" if r.get("status") == "verified" else "ACTIVE"
        note = (r.get("note") or "").strip()
        line = f"- [{status}] {r.get('type', 'Barrier')} at {r.get('place', 'Unknown location')}"
        if note:
            line += f": {note}"
        lines.append(line)
    return "\n".join(lines)


def _run_ecoroute(question: str, prompt: str, module_name: str = "EcoRoute") -> dict[str, Any]:
    """Execute a routed Gemini request and return structured metadata."""
    complexity, model, reason = classify(question)
    try:
        reply = ask_gemini(prompt, model=model)
        return {
            "ok": True,
            "module": module_name,
            "complexity": complexity,
            "selected_model": model,
            "reason": reason,
            "answer": reply,
            "measurement_note": "This prototype does not measure electricity, water, carbon, or cost savings.",
        }
    except RuntimeError as exc:
        return {
            "ok": False,
            "module": module_name,
            "complexity": complexity,
            "selected_model": model,
            "reason": reason,
            "error": str(exc),
        }
    except Exception as exc:
        fallback_model = os.getenv("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite")
        if model != fallback_model:
            try:
                reply = ask_gemini(prompt, model=fallback_model)
                return {
                    "ok": True,
                    "module": module_name,
                    "complexity": complexity,
                    "selected_model": fallback_model,
                    "reason": f"{reason} (Fell back to fast model.)",
                    "answer": reply,
                    "measurement_note": "This prototype does not measure electricity, water, carbon, or cost savings.",
                }
            except Exception as fallback_exc:
                exc = fallback_exc
        return {
            "ok": False,
            "module": module_name,
            "complexity": complexity,
            "selected_model": model,
            "reason": reason,
            "error": f"Gemini request failed ({type(exc).__name__}). Check your API key, quota, or try again.",
        }


def answer(question: str) -> dict[str, Any]:
    """Answer a general EcoRoute question."""
    prompt = (
        "Answer the user's request clearly and accurately. If uncertain, say so.\n\n"
        f"User request:\n{question}"
    )
    return _run_ecoroute(question, prompt, module_name="EcoRoute")


def answer_route_question(question: str, reports: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Answer an accessibility/routing question grounded in AccessPulse reports."""
    reports_context = _format_reports(reports)
    prompt = (
        "You are the AccessPulse AI Route & Accessibility Assistant powered by TrustAI EcoRoute.\n"
        "Use ONLY the live community barrier reports below when describing current street/station barriers. "
        "Do not invent street closures, elevator statuses, or live transit schedules not in the reports. "
        "Give practical, concise, step-by-step guidance and clearly note any active barriers to avoid or resolved ones.\n\n"
        f"Live AccessPulse barrier reports:\n{reports_context}\n\n"
        f"User question:\n{question}"
    )
    return _run_ecoroute(question, prompt, module_name="AccessPulse EcoRoute")


def answer_india_tourist(
    corridor: str,
    travel_mode: str,
    question: str,
    language: str = "English",
    reports: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Answer an India tourist travel, weather/road safety, or accessibility question via EcoRoute."""
    reports_context = _format_reports(reports)
    prompt = (
        "You are the AccessPulse & RouteRescue India Tourist Assistant powered by TrustAI EcoRoute.\n"
        "Help tourists traveling in India with practical, safety-first route guidance, monsoon/fog/hill-road precautions, "
        "accessible transit/heritage tips, and alternate-route planning.\n"
        "Be honest about limitations: do NOT invent real-time live traffic, live weather radar, or live train/flight schedules "
        "that are not provided. Recommend checking official IMD weather alerts, NHAI/state highway advisories, or local transit apps "
        "before departure.\n"
        f"Respond in {language}.\n\n"
        f"Selected India Corridor / Region: {corridor}\n"
        f"Travel Mode / Need: {travel_mode}\n"
        f"Community reports context:\n{reports_context}\n\n"
        f"Tourist question:\n{question}"
    )
    return _run_ecoroute(
        f"{corridor} {travel_mode} {question}",
        prompt,
        module_name="India Tourist · EcoRoute",
    )
