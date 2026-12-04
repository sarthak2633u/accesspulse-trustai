import asyncio
import json
import time
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "reports.json"

INITIAL_REPORTS = [
    {
        "id": "r1",
        "type": "Blocked curb ramp",
        "place": "Market St & 5th St",
        "note": "Delivery van blocking the curb cut on the south side.",
        "reporter": "A. Morgan",
        "status": "active",
        "severity": "High",
        "lat": 37.7837,
        "lng": -122.4080,
        "x": 342,
        "y": 235,
        "icon": "↗",
        "offset_min": 2,
    },
    {
        "id": "r2",
        "type": "Broken elevator",
        "place": "Powell St Station",
        "note": "Elevator at the Powell entrance is out of service.",
        "reporter": "R. Kim",
        "status": "active",
        "severity": "Critical",
        "lat": 37.7844,
        "lng": -122.4079,
        "x": 400,
        "y": 186,
        "icon": "↕",
        "offset_min": 18,
    },
    {
        "id": "r3",
        "type": "Construction obstruction",
        "place": "Van Ness Ave & Hayes St",
        "note": "Sidewalk narrowed; temporary ramp is available.",
        "reporter": "S. Patel",
        "status": "active",
        "severity": "Medium",
        "lat": 37.7770,
        "lng": -122.4192,
        "x": 248,
        "y": 278,
        "icon": "⚒",
        "offset_min": 37,
    },
    {
        "id": "r4",
        "type": "Blocked curb ramp",
        "place": "Embarcadero Station",
        "note": "Ramp is clear again. Verified by a nearby commuter.",
        "reporter": "J. Diaz",
        "status": "verified",
        "severity": "Low",
        "lat": 37.7929,
        "lng": -122.3968,
        "x": 550,
        "y": 244,
        "icon": "↗",
        "offset_min": 64,
    },
    {
        "id": "r5",
        "type": "Missing tactile paving",
        "place": "Union Square",
        "note": "Tactile tiles at the east crossing are damaged.",
        "reporter": "T. Chen",
        "status": "active",
        "severity": "Medium",
        "lat": 37.7879,
        "lng": -122.4074,
        "x": 373,
        "y": 159,
        "icon": "⠿",
        "offset_min": 89,
    },
]

PLACE_COORDS = {
    "Market St & 5th St": (342, 235),
    "Powell St Station": (400, 186),
    "Union Square": (373, 159),
    "Van Ness Ave & Hayes St": (248, 278),
    "Embarcadero Station": (550, 244),
    "Other nearby location": (321, 290),
}

PLACE_LATLNG = {
    "Market St & 5th St": (37.7837, -122.4080),
    "Powell St Station": (37.7844, -122.4079),
    "Union Square": (37.7879, -122.4074),
    "Van Ness Ave & Hayes St": (37.7770, -122.4192),
    "Embarcadero Station": (37.7929, -122.3968),
    "Other nearby location": (37.7815, -122.4125),
}

_subscribers: set[asyncio.Queue[str]] = set()


def _seed_reports() -> list[dict[str, Any]]:
    now = time.time()
    seeded = []
    for item in INITIAL_REPORTS:
        copy = dict(item)
        offset = copy.pop("offset_min", 0)
        copy["created_at"] = now - offset * 60
        seeded.append(copy)
    return seeded


def _load_raw() -> list[dict[str, Any]]:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        seeded = _seed_reports()
        _save_raw(seeded)
        return seeded
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list) and data:
            return data
    except Exception:
        pass
    seeded = _seed_reports()
    _save_raw(seeded)
    return seeded


def _save_raw(reports: list[dict[str, Any]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(reports, indent=2), encoding="utf-8")


def _hydrate(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    now = time.time()
    result = []
    for r in reports:
        item = dict(r)
        created_at = float(item.get("created_at", now))
        item["time"] = max(0, int((now - created_at) // 60))
        result.append(item)
    return result


def list_reports() -> list[dict[str, Any]]:
    """Return all persisted barrier reports with computed age in minutes."""
    return _hydrate(_load_raw())


def _icon_for_type(issue_type: str) -> str:
    lower = issue_type.lower()
    if "elevator" in lower:
        return "↕"
    if "construction" in lower:
        return "⚒"
    if "tactile" in lower:
        return "⠿"
    return "↗"


async def broadcast(event: str, payload: Any) -> None:
    """Push a real-time SSE event to all connected clients."""
    message = f"event: {event}\ndata: {json.dumps(payload)}\n\n"
    for queue in list(_subscribers):
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass


def subscribe() -> asyncio.Queue[str]:
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=32)
    _subscribers.add(queue)
    return queue


def unsubscribe(queue: asyncio.Queue[str]) -> None:
    _subscribers.discard(queue)


async def add_report(
    issue_type: str,
    place: str,
    note: str = "",
    reporter: str = "Community",
    severity: str = "Medium",
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    """Persist a new barrier report and broadcast the updated feed."""
    reports = _load_raw()
    x, y = PLACE_COORDS.get(place, (321, 290))
    default_lat, default_lng = PLACE_LATLNG.get(place, (37.7815, -122.4125))
    final_lat = float(lat) if lat is not None else default_lat
    final_lng = float(lng) if lng is not None else default_lng
    clean_sev = severity if severity in {"Critical", "High", "Medium", "Low"} else "Medium"
    now = time.time()
    new_report = {
        "id": f"r{int(now * 1000)}",
        "type": issue_type,
        "place": place,
        "note": note.strip(),
        "reporter": reporter.strip() or "Community",
        "status": "active",
        "severity": clean_sev,
        "lat": final_lat,
        "lng": final_lng,
        "x": x,
        "y": y,
        "icon": _icon_for_type(issue_type),
        "created_at": now,
    }
    reports.insert(0, new_report)
    _save_raw(reports)
    hydrated = _hydrate(reports)
    await broadcast("reports", hydrated)
    return hydrated[0]


async def verify_report(report_id: str) -> dict[str, Any] | None:
    """Mark a barrier report as verified/resolved and broadcast the update."""
    reports = _load_raw()
    target = None
    for r in reports:
        if r.get("id") == report_id:
            r["status"] = "verified"
            r["created_at"] = time.time()
            target = r
            break
    if target is None:
        return None
    _save_raw(reports)
    hydrated = _hydrate(reports)
    await broadcast("reports", hydrated)
    return next((x for x in hydrated if x["id"] == report_id), target)
