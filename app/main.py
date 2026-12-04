import asyncio
import json
from pathlib import Path
from typing import Any
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from app.services.auth import (
    authenticate_user,
    get_optional_user,
    register_user,
    require_user,
)
from app.services.ecoroute import (
    answer as ecoroute_answer,
    answer_india_tourist,
    answer_route_question,
)
from app.services.fraud import analyze_email, analyze_text, analyze_url
from app.services.gemini import is_configured
from app.services.reports import (
    add_report,
    list_reports,
    subscribe,
    unsubscribe,
    verify_report,
)
from app.services.scans_db import get_dashboard_stats, list_history
from app.services.shopguard import verify as shopguard_verify, verify_barrier_claim

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(
    title="AccessPulse + TrustAI",
    description="Real-time community accessibility barrier dashboard powered by TrustAI Gemini routing and evidence verification.",
    version="1.1.0",
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=12000)


class RouteAssistantRequest(BaseModel):
    question: str = Field(min_length=1, max_length=12000)
    reports: list[dict[str, Any]] = Field(default_factory=list)


class ShopRequest(BaseModel):
    product_name: str = Field(min_length=1, max_length=300)
    claims: str = Field(min_length=1, max_length=5000)
    source_text: str = Field(min_length=1, max_length=20000)


class VerifyClaimRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=300)
    claims: str = Field(min_length=1, max_length=5000)
    source_text: str = Field(min_length=1, max_length=20000)


class CreateReportRequest(BaseModel):
    type: str = Field(min_length=1, max_length=120)
    place: str = Field(min_length=1, max_length=160)
    note: str = Field(default="", max_length=1000)
    reporter: str = Field(default="Community", max_length=80)
    severity: str = Field(default="Medium", max_length=20)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class IndiaTouristRequest(BaseModel):
    corridor: str = Field(min_length=1, max_length=160)
    travel_mode: str = Field(default="Car / Cab", max_length=100)
    language: str = Field(default="English", max_length=40)
    question: str = Field(min_length=1, max_length=12000)


class ScanTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class ScanUrlRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class ScanEmailRequest(BaseModel):
    sender: str = Field(min_length=1, max_length=320)
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1, max_length=20000)
    headers: str = Field(default="", max_length=10000)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=6, max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=1, max_length=200)


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/trustai")
def trustai():
    return FileResponse(BASE_DIR / "trustai.html")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "app": "AccessPulse + TrustAI",
        "gemini_configured": is_configured(),
        "realtime": True,
    }


@app.post("/api/auth/register")
def auth_register(request: RegisterRequest):
    return register_user(request.name, request.email, request.password)


@app.post("/api/auth/login")
def auth_login(request: LoginRequest):
    return authenticate_user(request.email, request.password)


@app.get("/api/auth/me")
def auth_me(user: dict[str, Any] = Depends(require_user)):
    return {"ok": True, "user": user}


@app.get("/api/reports")
def get_reports():
    return {"ok": True, "reports": list_reports()}


@app.post("/api/reports")
async def create_report(request: CreateReportRequest, http_request: Request):
    user = get_optional_user(http_request)
    reporter = user["name"] if user else request.reporter
    report = await add_report(
        request.type,
        request.place,
        request.note,
        reporter,
        request.severity,
        request.lat,
        request.lng,
    )
    return {"ok": True, "report": report, "reports": list_reports()}


@app.post("/api/reports/{report_id}/verify")
async def resolve_report(report_id: str):
    report = await verify_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"ok": True, "report": report, "reports": list_reports()}


@app.get("/api/events")
async def events(request: Request):
    queue = subscribe()

    async def stream():
        try:
            yield f"event: reports\ndata: {json.dumps(list_reports())}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield message
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/route-assistant")
def route_assistant(request: RouteAssistantRequest):
    live_reports = request.reports or list_reports()
    return answer_route_question(request.question, live_reports)


@app.post("/api/india-tourist")
def india_tourist(request: IndiaTouristRequest):
    return answer_india_tourist(
        corridor=request.corridor,
        travel_mode=request.travel_mode,
        question=request.question,
        language=request.language,
        reports=list_reports(),
    )


@app.post("/api/verify-claim")
def verify_claim(request: VerifyClaimRequest):
    return verify_barrier_claim(request.subject, request.claims, request.source_text)


@app.post("/api/ecoroute")
def ecoroute(request: ChatRequest):
    return ecoroute_answer(request.question)


@app.post("/api/shopguard")
def shopguard(request: ShopRequest):
    return shopguard_verify(request.product_name, request.claims, request.source_text)


@app.post("/api/scan/text")
def scan_text(request: ScanTextRequest):
    return analyze_text(request.text)


@app.post("/api/scan/url")
def scan_url(request: ScanUrlRequest):
    return analyze_url(request.url)


@app.post("/api/scan/email")
def scan_email(request: ScanEmailRequest):
    return analyze_email(request.sender, request.subject, request.body, request.headers)


@app.get("/api/dashboard")
def dashboard():
    return {"ok": True, **get_dashboard_stats()}


@app.get("/api/history")
def history(scan_type: str = "all", risk_level: str = "all", limit: int = 50):
    return {"ok": True, "scans": list_history(scan_type=scan_type, risk_level=risk_level, limit=limit)}


@app.get("/styles.css")
def styles():
    return FileResponse(BASE_DIR / "styles.css", media_type="text/css")


@app.get("/app.js")
def frontend_script():
    return FileResponse(BASE_DIR / "app.js", media_type="text/javascript")
