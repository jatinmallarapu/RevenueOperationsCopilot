"""A loopback workbench; operator tokens and origin checks protect review mutations."""

import json
import os
import secrets

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

from gtm_copilot.config import ROOT, runtime
from gtm_copilot.models import Edit, NotesRequest, Review
from gtm_copilot.service import edit, propose
from gtm_copilot.store import Conflict, Store
from gtm_copilot.warehouse.build import health


def create_app(store=None):
    app = FastAPI(title="Parcel Revenue Operations", version="0.1.0")
    db = store or Store(runtime() / "crm.sqlite")
    token = os.getenv("PARCEL_OPERATOR_TOKEN") or secrets.token_urlsafe(32)
    app.state.token = token

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        from starlette.responses import JSONResponse

        host = request.headers.get("host", "").split(":")[0]
        if host not in {"127.0.0.1", "localhost", "testserver", "api"}:
            return JSONResponse({"detail": "Loopback deployment only"}, status_code=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin and origin not in {"http://127.0.0.1:8090", "http://localhost:8090"}:
                return JSONResponse({"detail": "Cross-origin mutation denied"}, status_code=403)
            if not secrets.compare_digest(request.headers.get("x-operator-token", ""), token):
                return JSONResponse({"detail": "Operator token required"}, status_code=401)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Conflict)
    async def conflict(request, exc):
        from starlette.responses import JSONResponse

        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.get("/health")
    def status():
        return {"status": "ok", "crm_mode": "local", "external_writes": False}

    @app.get("/", response_class=HTMLResponse)
    def dashboard():
        return (
            (ROOT / "src/gtm_copilot/dashboard/index.html")
            .read_text(encoding="utf-8")
            .replace("__OPERATOR_TOKEN__", token)
        )

    @app.get("/api/workbench")
    def workbench():
        with db.connect() as c:
            companies = [db.decode(r) for r in c.execute("SELECT * FROM companies ORDER BY domain")]
            tasks = [dict(r) for r in c.execute("SELECT * FROM tasks")]
        results_path = ROOT / "evals/results/report.json"
        result = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else None
        return {
            "deals": db.deals(),
            "proposals": db.proposals(),
            "companies": companies,
            "health": health(runtime()),
            "tasks": tasks,
            "events": db.events(),
            "eval": result,
            "mode": "synthetic local CRM",
            "human_impact": "Not measured",
        }

    @app.get("/api/samples")
    def samples():
        return json.loads((ROOT / "data/demo/notes.json").read_text(encoding="utf-8"))

    @app.post("/api/proposals")
    def extract(body: NotesRequest):
        try:
            return propose(db, body.deal_id, body.notes, body.provider)
        except KeyError as exc:
            raise HTTPException(404, "Deal not found") from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            # Provider diagnostics must not echo request bodies, credentials or raw notes.
            raise HTTPException(502, "Extraction provider failed; no CRM fields were changed") from exc

    @app.post("/api/proposals/{pid}/review")
    def review(pid: str, body: Review):
        try:
            return db.review(pid, body.version, body.decision, "local-operator")
        except KeyError as exc:
            raise HTTPException(404, "Proposal not found") from exc

    @app.patch("/api/proposals/{pid}")
    def revise(pid: str, body: Edit):
        try:
            return edit(db, pid, body.version, body.facts, "local-operator")
        except KeyError as exc:
            raise HTTPException(404, "Proposal not found") from exc
        except Conflict:
            raise
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    return app


app = create_app()
