from app.services.gemini import ask_gemini


def _run_evidence_check(prompt: str, source_text: str, module_name: str, empty_msg: str) -> dict:
    """Run an evidence-grounded Gemini comparison against user-supplied source text."""
    if not source_text.strip():
        return {"ok": False, "error": empty_msg}

    try:
        report = ask_gemini(prompt)
        return {
            "ok": True,
            "module": module_name,
            "evidence_basis": "Only the source text pasted by the user was checked.",
            "report": report,
            "warning": "This is an AI-assisted comparison, not independent authentication of the source.",
        }
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception:
        return {
            "ok": False,
            "error": "Gemini request failed. Check your API key, model access, quota, and server logs.",
        }


def verify(product_name: str, claims: str, source_text: str) -> dict:
    """Verify product claims against user-supplied source text (TrustAI ShopGuard)."""
    prompt = f"""
You are ShopGuard, a cautious product-claim checking assistant.
Compare the buyer/seller claims ONLY against the supplied source text.
Do not use outside knowledge and do not assume missing facts.
For each claim, classify it as:
- SUPPORTED: directly supported by the source text
- CONTRADICTED: the source text clearly says something different
- NOT FOUND: the source text does not establish the claim
Separate official-source facts from seller claims if the text identifies them.
Never claim that a source is official unless the supplied text itself establishes that.
Flag ambiguous wording. Do not invent warranty, seller, return, or specification details.
Return a concise report with sections: Overall result, Claim-by-claim checks, Missing evidence, Buyer advice.
Use plain language.

Product: {product_name}

Claims to check:
{claims}

Source text supplied by user:
{source_text}
"""
    return _run_evidence_check(
        prompt,
        source_text,
        module_name="ShopGuard",
        empty_msg="Add official product or retailer source text before checking. ShopGuard will not invent verification without evidence.",
    )


def verify_barrier_claim(subject: str, claims: str, source_text: str) -> dict:
    """Verify an accessibility barrier report or resolution claim against pasted agency/311 text."""
    prompt = f"""
You are TrustAI Guard inside AccessPulse, a cautious accessibility-report verification assistant.
Compare the community report or resolution claims ONLY against the supplied source text (e.g., SFMTA/BART alert, 311 update, or city notice).
Do not use outside knowledge and do not assume missing facts.
For each claim, classify it as:
- SUPPORTED: directly supported by the source text
- CONTRADICTED: the source text clearly says something different
- NOT FOUND: the source text does not establish the claim
Never claim that a source is official unless the supplied text itself establishes that.
Flag ambiguous wording or missing dates/locations.
Return a concise report with sections: Overall result, Claim-by-claim checks, Missing evidence, Next step.
Use plain language.

Barrier / Location: {subject}

Report or status claims to check:
{claims}

Source text supplied by user:
{source_text}
"""
    return _run_evidence_check(
        prompt,
        source_text,
        module_name="AccessPulse TrustAI Guard",
        empty_msg="Paste transit alert, 311 update, or notice text before checking. TrustAI Guard will not invent verification without evidence.",
    )
