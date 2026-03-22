import asyncio
import json
import os
import re
import shutil
import time
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

load_dotenv()

from agno.os import AgentOS
from fastapi import HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from agent import agent, agent_anthropic
from export_paths import get_export_path, get_export_timestamp

_SERVER_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORTS_DIR = os.path.join(_SERVER_DIR, "exports")
os.makedirs(EXPORTS_DIR, exist_ok=True)

# Build the AgentOS FastAPI application
_ALL_AGENTS = [agent, agent_anthropic]
agent_os = AgentOS(agents=_ALL_AGENTS, tracing=False)
app = agent_os.get_app()

# Maps model class name → design-system provider key
_MODEL_PROVIDER: dict[str, str] = {
    "Claude": "anthropic",
    "Groq": "groq",
    "OpenAIChat": "openai",
}


def _get_agent_key(a) -> str:
    """Return the best available identifier for an agent instance."""
    return getattr(a, "agent_id", None) or getattr(a, "id", None) or a.name or ""


def _resolve_agent(agent_id: str) -> tuple[object, str]:
    """Return (agent_instance, provider_key) for a given agent_id.

    Tries an exact match against whatever ID attribute agno exposes,
    then falls back to a case-insensitive name substring match so the
    function works regardless of whether the installed agno version uses
    ``agent_id``, ``id``, or ``name`` as the primary identifier.
    """
    # Exact match
    for a in _ALL_AGENTS:
        if _get_agent_key(a) == agent_id:
            return a, _MODEL_PROVIDER.get(type(a.model).__name__, "groq")
    # Fuzzy name match (agent_id sent by the UI may be a slug of the name)
    for a in _ALL_AGENTS:
        name = (a.name or "").lower()
        if name and (agent_id.lower() in name or name in agent_id.lower()):
            return a, _MODEL_PROVIDER.get(type(a.model).__name__, "groq")
    # Default to first agent
    a = _ALL_AGENTS[0]
    return a, _MODEL_PROVIDER.get(type(a.model).__name__, "groq")


# Allow agent-ui (localhost:3000) and designers-app (localhost:5173) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "https://os.agno.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve extracted sites and design systems as static files
app.mount(
    "/exports",
    StaticFiles(directory=EXPORTS_DIR, html=True),
    name="exports",
)


@app.delete("/api/exports/{export_id}")
def delete_export(export_id: str) -> dict:
    """Delete an extracted design system folder."""
    safe_export_id = os.path.basename(export_id)
    path = os.path.join(EXPORTS_DIR, safe_export_id)
    if not os.path.isdir(path):
        raise HTTPException(status_code=404, detail="Export not found")
    shutil.rmtree(path)
    return {"ok": True}


_executor = ThreadPoolExecutor(max_workers=4)

# Regex that matches URLs with or without protocol prefix
_URL_RE = re.compile(
    r"(?:https?://|www\.)\S+|(?<!\w)[\w-]+\.(?:com|io|org|net|dev|app|co|br|xyz|ai)(?:/\S*)?",
    re.IGNORECASE,
)


def _extract_url(text: str) -> str | None:
    m = _URL_RE.search(text)
    if not m:
        return None
    url = m.group(0).rstrip(".,;:)'\"")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _format_sse(event_name: str, payload: dict) -> str:
    body = json.dumps(payload, ensure_ascii=False)
    return f"event: {event_name}\ndata: {body}\n\n"


def _sse_run_started(session_id: str | None) -> str:
    return _format_sse(
        "RunStarted",
        {
            "event": "RunStarted",
            "content": None,
            "content_type": "text",
            "agent_id": "design-system-extractor",
            "session_id": session_id,
            "created_at": int(time.time()),
        },
    )


def _sse_content(text: str, session_id: str | None) -> str:
    return _format_sse(
        "RunResponse",
        {
            "event": "RunResponse",
            "content": text,
            "content_type": "text",
            "agent_id": "design-system-extractor",
            "session_id": session_id,
            "created_at": int(time.time()),
        },
    )


def _sse_run_completed(session_id: str | None) -> str:
    return _format_sse(
        "RunCompleted",
        {
            "event": "RunCompleted",
            "content": None,
            "content_type": "text",
            "agent_id": "design-system-extractor",
            "session_id": session_id,
            "created_at": int(time.time()),
        },
    )


def _sse_error(msg: str, session_id: str | None) -> str:
    return _format_sse(
        "RunError",
        {
            "event": "RunError",
            "content": msg,
            "content_type": "text",
            "agent_id": "design-system-extractor",
            "session_id": session_id,
            "created_at": int(time.time()),
        },
    )


async def _run_agent_sse(
    message: str, session_id: str | None, agent_id: str = ""
) -> AsyncIterator[str]:
    _selected_agent, _provider = _resolve_agent(agent_id)
    yield _sse_run_started(session_id)

    url = _extract_url(message)

    if url:
        # ── Direct extraction flow with real-time log streaming ──────────────

        yield _sse_content(f"🔍 **Iniciando extração de:** `{url}`\n\n", session_id)

        log_queue: asyncio.Queue[str | None] = asyncio.Queue()
        loop = asyncio.get_running_loop()
        result: dict = {}

        def _log(msg: str) -> None:
            asyncio.run_coroutine_threadsafe(log_queue.put(msg), loop)

        def _do_extract() -> None:
            import sys

            sys.path.insert(0, _SERVER_DIR)
            from downloader import (
                WebsiteDownloader,
                take_preview_screenshot,
            )

            export_path = get_export_path(EXPORTS_DIR, url)
            os.makedirs(export_path, exist_ok=True)
            try:
                dl = WebsiteDownloader(url, export_path, log_callback=_log)
                success = dl.process()
                if success:
                    _log("📸 Capturando screenshot para preview...")
                    take_preview_screenshot(export_path)
                    result["path"] = export_path
                    result["assets"] = len(dl.resource_cache)
                else:
                    result["error"] = "Falha na extração do site."
            except Exception as exc:
                result["error"] = str(exc)
            finally:
                asyncio.run_coroutine_threadsafe(log_queue.put(None), loop)  # sentinel

        future = loop.run_in_executor(_executor, _do_extract)

        # Drain log queue until sentinel (None) arrives
        while True:
            try:
                msg = await asyncio.wait_for(log_queue.get(), timeout=120)
            except asyncio.TimeoutError:
                break
            if msg is None:
                break
            yield _sse_content(f"{msg}\n\n", session_id)

        await future  # propagate any executor exception

        if result.get("error"):
            yield _sse_content(
                f"\n❌ **Erro na extração:** {result['error']}\n", session_id
            )
            yield _sse_run_completed(session_id)
            return

        export_path = result["path"]
        assets = result.get("assets", 0)
        export_id = os.path.basename(export_path)
        yield _sse_content(
            f"\n✅ **Extração concluída!** `{assets}` assets salvos.\n\n"
            f"---\n\n"
            f"Clique no botão abaixo para gerar o Design System na IDE de sua preferência.\n\n"
            f'[IDE_ACTION:{{"export_id":"{export_id}","domain":"{export_id}"}}]',
            session_id,
        )

    else:
        # ── Conversational fallback via Agno agent ───────────────────────────
        try:
            async for chunk in _selected_agent.arun(
                input=message,
                stream=True,
                stream_events=True,
                session_id=session_id or None,
            ):
                try:
                    payload = chunk.model_dump(mode="json", exclude_none=True)
                except Exception:
                    payload = {
                        "event": getattr(chunk, "event", "RunResponse"),
                        "content": str(getattr(chunk, "content", "")),
                        "created_at": int(time.time()),
                    }
                event_name = payload.get("event", "RunResponse")
                yield _format_sse(str(event_name), payload)
        except Exception as exc:
            yield _sse_error(f"Erro ao executar agente: {exc}", session_id)

    yield _sse_run_completed(session_id)


@app.post("/agent-ui/agents/{agent_id}/runs/sse")
async def agent_run_sse(agent_id: str, request: Request):
    form = await request.form()
    message = str(form.get("message", ""))
    session_id = str(form.get("session_id", "")) or None
    return StreamingResponse(
        _run_agent_sse(message, session_id, agent_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/agent-ui/teams/{team_id}/runs/sse")
async def team_run_sse(team_id: str, request: Request):
    # No teams configured — return a graceful error event
    async def _error() -> AsyncIterator[str]:
        payload = {
            "event": "RunError",
            "content": "Teams não configurados neste servidor.",
            "content_type": "text/plain",
            "created_at": int(time.time()),
        }
        yield _format_sse("RunError", payload)

    return StreamingResponse(
        _error(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── Health check ────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}


# ── API: list all generated exports ────────────────────────────────────────────
@app.get("/api/exports")
@app.get("/exports-list")
async def list_exports():
    """Return metadata for every extracted site folder inside exports/."""
    result = []
    if not os.path.exists(EXPORTS_DIR):
        return result

    for export_id in sorted(os.listdir(EXPORTS_DIR)):
        export_path = os.path.join(EXPORTS_DIR, export_id)
        if not os.path.isdir(export_path):
            continue

        has_index = os.path.exists(os.path.join(export_path, "index.html"))
        has_design_system = os.path.exists(
            os.path.join(export_path, "design-system.html")
        )
        if not has_index and not has_design_system:
            continue

        has_preview = os.path.exists(os.path.join(export_path, "preview.png"))
        date_str = get_export_timestamp(export_path)

        result.append(
            {
                "id": export_id,
                "domain": export_id,
                "extracted_at": date_str,
                "site_url": f"/exports/{export_id}/index.html" if has_index else None,
                "design_system_url": (
                    f"/exports/{export_id}/design-system.html"
                    if has_design_system
                    else None
                ),
                "preview_url": (
                    f"/exports/{export_id}/preview.png" if has_preview else None
                ),
            }
        )

    result.sort(key=lambda x: x["extracted_at"] or "", reverse=True)
    return result


# ── IDE launch endpoint ──────────────────────────────────────────────────────
_PROMPT_FILE = os.path.join(
    os.path.dirname(_SERVER_DIR), "prompt", "extract-design-system.md"
)

# When running inside Docker the container paths (e.g. /app/server/exports/…)
# don't match the host filesystem.  Set HOST_PROJECT_DIR to the absolute path
# of the project root on the **host** so IDE URIs point to the right place.
# Example: HOST_PROJECT_DIR=/Users/you/projects/design-system
_HOST_PROJECT_DIR = os.environ.get("HOST_PROJECT_DIR", "")


@app.post("/api/ide-launch")
async def ide_launch(request: Request):
    """Prepare files for IDE-based design-system generation and return launch info."""
    body = await request.json()
    export_id: str = body.get("export_id", "")
    ide: str = body.get("ide", "vscode")

    export_dir = os.path.join(EXPORTS_DIR, export_id)
    if not os.path.isdir(export_dir):
        raise HTTPException(status_code=404, detail="Export not found")

    # Copy prompt into the export folder so the IDE has it alongside the HTML
    prompt_dest = os.path.join(export_dir, "extract-design-system.md")
    if os.path.isfile(_PROMPT_FILE):
        shutil.copy2(_PROMPT_FILE, prompt_dest)

    # Read prompt and replace $ARGUMENTS placeholder with index.html path
    index_path = os.path.join(export_dir, "index.html")
    chat_message = ""
    if os.path.isfile(prompt_dest):
        with open(prompt_dest, "r", encoding="utf-8") as f:
            chat_message = f.read()

    # Resolve the host-side path (needed when running inside Docker)
    if _HOST_PROJECT_DIR:
        # Container: /app/server/exports/X  →  Host: <HOST_PROJECT_DIR>/server/exports/X
        rel = os.path.relpath(export_dir, os.path.dirname(_SERVER_DIR))
        host_dir = os.path.join(_HOST_PROJECT_DIR, rel)
    else:
        host_dir = export_dir

    # Use host path in prompt so the IDE can resolve the file
    host_index = os.path.join(host_dir, "index.html")
    chat_message = (
        chat_message.replace("$ARGUMENTS", host_index) if chat_message else ""
    )

    # Build IDE-specific launch info
    launch_uri = ""
    cli_command = ""

    if ide == "vscode":
        launch_uri = f"vscode://file{host_dir}"
        cli_command = f'code "{host_dir}"'
    elif ide == "cursor":
        launch_uri = f"cursor://file{host_dir}"
        cli_command = f'cursor "{host_dir}"'
    elif ide == "claude":
        cli_command = f'cd "{host_dir}" && claude'
    elif ide == "codex":
        cli_command = f'cd "{host_dir}" && codex'

    return {
        "export_dir": host_dir,
        "launch_uri": launch_uri,
        "cli_command": cli_command,
        "chat_message": chat_message,
        "ide": ide,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=7777)
