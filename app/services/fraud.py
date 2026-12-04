import ipaddress
import re
from typing import Any
from urllib.parse import urlparse
from app.services.gemini import ask_gemini, is_configured
from app.services.scans_db import save_scan

SUSPICIOUS_TLDS = {
    ".xyz", ".top", ".tk", ".ml", ".ga", ".cf", ".gq", ".zip", ".mov",
    ".click", ".work", ".loan", ".buzz", ".rest",
}
URL_SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly",
    "rebrand.ly", "cutt.ly", "rb.gy",
}
BRAND_KEYWORDS = {
    "paypal", "amazon", "google", "apple", "microsoft", "netflix",
    "sbi", "hdfc", "icici", "axis", "paytm", "phonepe", "upi", "irctc",
    "dhl", "fedex", "usps", "bankofamerica", "chase", "wellsfargo",
}
FREE_EMAIL_DOMAINS = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "proton.me",
    "aol.com", "mail.com", "yandex.com",
}


def _classify_score(score: int) -> tuple[str, str, list[str]]:
    clamped = max(0, min(100, score))
    if clamped >= 65:
        return (
            "High",
            "Multiple serious fraud indicators detected. Avoid interacting until independently verified.",
            [
                "Do not click links, download attachments, or reply with personal/financial details.",
                "Verify directly using an official website or phone number you look up independently.",
                "If money or credentials were shared, contact your bank/provider immediately.",
            ],
        )
    if clamped >= 30:
        return (
            "Medium",
            "Some suspicious characteristics require further verification.",
            [
                "Pause before acting on urgent requests or clicking embedded links.",
                "Cross-check the sender or domain against official sources.",
                "Never share OTPs, PINs, passwords, or KYC documents over unverified channels.",
            ],
        )
    return (
        "Low",
        "No significant indicators found. This does not guarantee safety.",
        [
            "Still verify unexpected requests for money, logins, or sensitive data.",
            "Check the full domain name carefully before signing in.",
        ],
    )


def _optional_gemini_summary(scan_type: str, content: str, indicators: list[str], risk_level: str) -> str | None:
    """Optionally generate a concise plain-language explanation via Gemini without overriding the deterministic verdict."""
    if not is_configured():
        return None
    try:
        prompt = (
            "You are TrustAI, an explainable fraud & scam analysis assistant.\n"
            f"A deterministic {scan_type} scan produced Risk Level: {risk_level}.\n"
            f"Detected indicators: {', '.join(indicators) if indicators else 'None'}.\n"
            "In 2-3 concise sentences, explain why these indicators matter (or what to stay cautious about if none were found). "
            "Never guarantee that something is 100% safe.\n\n"
            f"Submitted content (truncated):\n{content[:1200]}"
        )
        return ask_gemini(prompt)
    except Exception:
        return None


def _score_text_signals(text: str) -> tuple[int, str, list[str]]:
    score = 0
    indicators: list[str] = []
    categories: list[str] = []

    checks = [
        (
            r"\b(urgent|immediately|within\s+\d+\s*(hours?|mins?|minutes?)|act now|final notice|account\s*(suspended|blocked|locked))\b",
            25,
            "Urgency or account-suspension pressure",
            "Urgency / Account Alert",
        ),
        (
            r"\b(otp|pin|cvv|password|passcode|kyc|aadhaar|pan\s*card|ssn|social security|verify your identity|bank details)\b",
            30,
            "Requests sensitive credentials, OTP, PIN, or KYC/ID data",
            "Credential / Identity Harvesting",
        ),
        (
            r"\b(wire transfer|gift card|bitcoin|crypto|usdt|upi\s*collect|send money|processing fee|advance fee|refund fee)\b",
            30,
            "Suspicious payment method or advance-fee request",
            "Financial Scam",
        ),
        (
            r"\b(won|winner|lottery|prize|jackpot|claim your reward|congratulations!|selected for a cash)\b",
            28,
            "Unusual prize, lottery, or reward claim",
            "Prize / Lottery Scam",
        ),
        (
            r"\b(irs|tax authority|police|customs|fedex|dhl|rbi|sbi|hdfc|icici|paypal|amazon support|tech support)\b",
            18,
            "Potential brand or government authority impersonation",
            "Impersonation",
        ),
        (
            r"https?://\S+",
            12,
            "Contains external link(s) requiring verification",
            "Suspicious Link",
        ),
    ]

    for pattern, weight, label, cat in checks:
        if re.search(pattern, text, re.I):
            score += weight
            indicators.append(label)
            categories.append(cat)

    category = categories[0] if categories else "General Message"
    return min(100, score), category, indicators


def analyze_text(text: str) -> dict[str, Any]:
    """Analyze suspicious text/SMS/chat content for scam indicators."""
    score, category, indicators = _score_text_signals(text)
    risk_level, base_summary, recs = _classify_score(score)
    ai_note = _optional_gemini_summary("text", text, indicators, risk_level)
    explanation = ai_note or (
        f"{base_summary} "
        + (f"Flagged signals: {'; '.join(indicators)}." if indicators else "No common scam phrases were matched.")
    )
    record = save_scan(
        scan_type="text",
        target_preview=text,
        risk_level=risk_level,
        risk_score=score,
        category=category,
        indicators=indicators,
        explanation=explanation,
        recommendations=recs,
    )
    return {"ok": True, "scan": record, "ai_enhanced": bool(ai_note)}


def _is_restricted_host(hostname: str) -> bool:
    """SSRF guard: block localhost, private/link-local/reserved IPs, and cloud metadata hosts."""
    host = hostname.lower().strip("[]")
    if not host or host in {"localhost", "localhost.localdomain", "metadata.google.internal"}:
        return True
    if host.endswith(".local") or host.endswith(".internal"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return False


def analyze_url(raw_url: str) -> dict[str, Any]:
    """Perform SSRF-safe static & structural risk analysis on a URL without fetching it."""
    url = raw_url.strip()
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = "http://" + url

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host:
        return {"ok": False, "error": "Please enter a valid URL including a domain name."}

    if _is_restricted_host(host):
        return {
            "ok": False,
            "error": "Blocked by SSRF protection: internal, localhost, private IP, and metadata addresses cannot be scanned.",
        }

    score = 0
    indicators: list[str] = []
    category = "URL Structure"

    if parsed.scheme != "https":
        score += 20
        indicators.append("Does not use HTTPS encryption")

    if "@" in (parsed.netloc or ""):
        score += 35
        indicators.append("Contains '@' credential/obfuscation trick in URL")
        category = "Deceptive URL"

    if "xn--" in host:
        score += 35
        indicators.append("Uses punycode (xn--) which can disguise lookalike characters")
        category = "Homograph / Lookalike"

    try:
        ipaddress.ip_address(host)
        score += 35
        indicators.append("Uses a raw public IP address instead of a domain name")
        category = "Suspicious Host"
    except ValueError:
        pass

    if any(host.endswith(tld) for tld in SUSPICIOUS_TLDS):
        score += 22
        indicators.append("Uses a high-abuse / uncommon top-level domain")

    if host in URL_SHORTENERS:
        score += 20
        indicators.append("Uses a URL shortener that hides the final destination")

    if host.count(".") >= 3:
        score += 15
        indicators.append("Excessive subdomains (common in phishing links)")

    full_lower = url.lower()
    matched_brands = [b for b in BRAND_KEYWORDS if b in full_lower and not host.endswith(f"{b}.com") and not host.endswith(f"{b}.in") and not host.endswith(f"{b}.co.in")]
    if matched_brands:
        score += 30
        indicators.append(f"Mentions brand/bank keyword ({', '.join(matched_brands[:2])}) on an unverified domain")
        category = "Brand Impersonation"

    if re.search(r"/(login|signin|verify|update|kyc|secure|account|confirm)\b", parsed.path.lower()):
        score += 18
        indicators.append("Path contains sensitive login/verification keywords")

    if len(url) > 110:
        score += 10
        indicators.append("Unusually long URL string")

    score = min(100, score)
    risk_level, base_summary, recs = _classify_score(score)
    ai_note = _optional_gemini_summary("URL", url, indicators, risk_level)
    explanation = ai_note or (
        f"{base_summary} "
        + (f"Static URL checks flagged: {'; '.join(indicators)}." if indicators else "No structural red flags detected in URL syntax.")
    )
    record = save_scan(
        scan_type="url",
        target_preview=url,
        risk_level=risk_level,
        risk_score=score,
        category=category,
        indicators=indicators,
        explanation=explanation,
        recommendations=recs,
    )
    return {"ok": True, "scan": record, "ai_enhanced": bool(ai_note), "ssrf_protected": True}


def analyze_email(sender: str, subject: str, body: str, headers: str = "") -> dict[str, Any]:
    """Analyze email sender, subject, wording, links, and optional authentication headers."""
    combined = f"{subject}\n{body}"
    score, category, indicators = _score_text_signals(combined)

    sender_clean = sender.strip().lower()
    domain_match = re.search(r"@([a-z0-9.-]+\.[a-z]{2,})", sender_clean)
    sender_domain = domain_match.group(1) if domain_match else ""

    if sender_domain in FREE_EMAIL_DOMAINS and any(b in combined.lower() or b in sender_clean for b in BRAND_KEYWORDS):
        score += 30
        indicators.append(f"Sender uses free webmail ({sender_domain}) while referencing a bank or major brand")
        category = "Sender Spoofing"

    if headers.strip():
        h_lower = headers.lower()
        if re.search(r"(spf|dkim|dmarc)\s*[:=]\s*(fail|softfail|none)", h_lower):
            score += 30
            indicators.append("Email authentication header (SPF/DKIM/DMARC) indicates fail or missing")
            category = "Authentication Failure"

    if re.search(r"\b(attachment|invoice\.zip|\.exe|\.html|\.scr|remittance)\b", combined, re.I):
        score += 20
        indicators.append("References potentially risky attachment or invoice file")

    score = min(100, score)
    risk_level, base_summary, recs = _classify_score(score)
    ai_note = _optional_gemini_summary("email", f"From: {sender}\nSubject: {subject}\n{body}", indicators, risk_level)
    explanation = ai_note or (
        f"{base_summary} "
        + (f"Email checks flagged: {'; '.join(indicators)}." if indicators else "No obvious email fraud indicators matched.")
    )
    record = save_scan(
        scan_type="email",
        target_preview=f"{sender} — {subject}",
        risk_level=risk_level,
        risk_score=score,
        category=category,
        indicators=indicators,
        explanation=explanation,
        recommendations=recs,
    )
    return {"ok": True, "scan": record, "ai_enhanced": bool(ai_note)}
