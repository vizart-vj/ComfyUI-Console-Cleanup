from __future__ import annotations

from aiohttp import web
from server import PromptServer

import sys

_pre = sys.modules.get("_comfy_console_cleanup_filter")
if _pre is not None:
    DEFAULT_CONFIG = _pre.DEFAULT_CONFIG
    get_state = _pre.get_state
else:
    from .console_filter import DEFAULT_CONFIG, get_state

WEB_DIRECTORY = "./web"
NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

state = get_state()


@PromptServer.instance.routes.get("/console_cleanup/config")
async def console_cleanup_get_config(request):
    return web.json_response({
        "config": dict(state.config),
        "defaults": dict(DEFAULT_CONFIG),
        "stats": {
            "filtered_total": state.filtered_total,
            "filtered_by_rule": dict(state.filtered_by_rule),
        },
    })


@PromptServer.instance.routes.post("/console_cleanup/config")
async def console_cleanup_set_config(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "invalid JSON"}, status=400)
    if not isinstance(data, dict):
        return web.json_response({"error": "expected object"}, status=400)
    cfg = state.update(data)
    return web.json_response({
        "ok": True,
        "config": cfg,
        "stats": {
            "filtered_total": state.filtered_total,
            "filtered_by_rule": dict(state.filtered_by_rule),
        },
    })


@PromptServer.instance.routes.post("/console_cleanup/reset")
async def console_cleanup_reset(request):
    cfg = state.update(dict(DEFAULT_CONFIG))
    return web.json_response({"ok": True, "config": cfg})


__all__ = ["WEB_DIRECTORY", "NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
