from __future__ import annotations

import json
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = {
    "enabled": True,
    "hide_registry_progress": True,
    "hide_fetch_data_sources": False,
    "hide_manager_cache_chatter": False,
    "hide_registry_connectivity_chatter": False,
    "hide_duplicate_lines": False,
    "custom_patterns": [],
}

_LOCK = threading.RLock()


def _config_path() -> Path:
    try:
        import folder_paths
        root = Path(folder_paths.get_user_directory()) / "default" / "ComfyUI-Console-Cleanup"
    except Exception:
        root = Path(__file__).resolve().parent
    root.mkdir(parents=True, exist_ok=True)
    return root / "config.json"


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    path = _config_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in DEFAULT_CONFIG:
                    if key in data:
                        cfg[key] = data[key]
    except Exception as e:
        try:
            sys.__stderr__.write(f"[Console Cleanup] Could not read config: {e}\n")
        except Exception:
            pass
    cfg["custom_patterns"] = [str(x) for x in cfg.get("custom_patterns", []) if str(x).strip()]
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    path = _config_path()
    clean = dict(DEFAULT_CONFIG)
    for key in clean:
        if key in cfg:
            clean[key] = cfg[key]
    clean["custom_patterns"] = [str(x) for x in clean.get("custom_patterns", []) if str(x).strip()]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class FilterState:
    def __init__(self):
        self.config = load_config()
        self.filtered_total = 0
        self.filtered_by_rule: dict[str, int] = {}
        self.last_line: str | None = None
        self.custom_regex: list[re.Pattern[str]] = []
        self.compile_patterns()

    def compile_patterns(self) -> None:
        compiled = []
        for pattern in self.config.get("custom_patterns", []):
            try:
                compiled.append(re.compile(pattern))
            except re.error:
                pass
        self.custom_regex = compiled

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with _LOCK:
            for key, default in DEFAULT_CONFIG.items():
                if key not in patch:
                    continue
                if isinstance(default, bool):
                    self.config[key] = bool(patch[key])
                elif isinstance(default, list):
                    value = patch[key]
                    if isinstance(value, str):
                        value = [x.strip() for x in value.splitlines() if x.strip()]
                    self.config[key] = [str(x) for x in (value or []) if str(x).strip()]
            self.compile_patterns()
            save_config(self.config)
            return dict(self.config)

    def _hit(self, rule: str) -> bool:
        self.filtered_total += 1
        self.filtered_by_rule[rule] = self.filtered_by_rule.get(rule, 0) + 1
        return True

    def should_hide(self, text: str) -> bool:
        cfg = self.config
        if not cfg.get("enabled", True):
            return False

        stripped = text.strip("\r\n")
        if not stripped:
            return False

        if cfg.get("hide_registry_progress", True) and re.search(r"(?:^|\s)FETCH\s+ComfyRegistry\s+Data:\s*\d+\s*/\s*\d+", stripped, re.I):
            return self._hit("registry_progress")

        if cfg.get("hide_fetch_data_sources", False) and re.search(r"(?:^|\s)FETCH\s+DATA\s+from:", stripped, re.I):
            return self._hit("fetch_data_sources")

        if cfg.get("hide_manager_cache_chatter", False):
            if re.search(r"\[ComfyUI-Manager\].*(?:cache|startup tasks|registry).*(?:updated|completed|loaded|done)", stripped, re.I):
                return self._hit("manager_cache_chatter")

        if cfg.get("hide_registry_connectivity_chatter", False):
            if re.search(r"(?:Cannot connect to comfyregistry|switching to local mode|registry.*network error)", stripped, re.I):
                return self._hit("registry_connectivity_chatter")

        for rx in self.custom_regex:
            try:
                if rx.search(stripped):
                    return self._hit("custom_pattern")
            except Exception:
                pass

        if cfg.get("hide_duplicate_lines", False):
            normalized = stripped.rstrip()
            if normalized and normalized == self.last_line:
                return self._hit("duplicate_line")
            self.last_line = normalized
        else:
            self.last_line = stripped.rstrip()

        return False


class FilteringStream:
    def __init__(self, wrapped, state: FilterState):
        self._wrapped = wrapped
        self._state = state
        self._console_cleanup_proxy = True
        # Some producers (notably ComfyUI-Manager registry progress) call
        # write("FETCH ...") and write("\n") separately.  If the first
        # fragment is filtered, remember that the immediately following bare
        # line terminator belongs to the same hidden logical line.
        self._suppress_next_line_ending = False

    @staticmethod
    def _is_bare_line_ending(text: str) -> bool:
        return bool(text) and not text.strip("\r\n")

    def write(self, data):
        if not isinstance(data, str) or not data:
            return self._wrapped.write(data)

        # Handle a newline/CR emitted in a separate write() after a hidden
        # fragment.  Consume only line-ending characters; any real payload
        # cancels the pending suppression so unrelated output is never lost.
        if self._suppress_next_line_ending:
            if self._is_bare_line_ending(data):
                self._suppress_next_line_ending = False
                return len(data)
            self._suppress_next_line_ending = False

        # Keep each logical console fragment independent so tqdm/ANSI output is
        # not buffered. This preserves progress bars and normal console timing.
        parts = re.split(r"(?<=[\n\r])", data)
        visible = []
        for part in parts:
            if not part:
                continue

            hidden = self._state.should_hide(part)
            if hidden:
                # If the filtered fragment did not itself carry a terminator,
                # suppress one subsequent standalone CR/LF write as well.
                if not part.endswith(("\n", "\r")):
                    self._suppress_next_line_ending = True
                else:
                    self._suppress_next_line_ending = False
                continue

            # A visible payload proves any pending hidden-line terminator is no
            # longer associated with the previous filtered fragment.
            if part.strip("\r\n"):
                self._suppress_next_line_ending = False
            visible.append(part)

        if not visible:
            return len(data)
        self._wrapped.write("".join(visible))
        return len(data)

    def flush(self):
        return self._wrapped.flush()

    def isatty(self):
        try:
            return self._wrapped.isatty()
        except Exception:
            return False

    def fileno(self):
        return self._wrapped.fileno()

    @property
    def encoding(self):
        return getattr(self._wrapped, "encoding", "utf-8")

    @property
    def errors(self):
        return getattr(self._wrapped, "errors", None)

    def __getattr__(self, name):
        return getattr(self._wrapped, name)


def install_filter() -> FilterState:
    existing = getattr(sys, "_comfy_console_cleanup_state", None)
    if existing is not None and hasattr(existing, "config") and hasattr(existing, "should_hide"):
        state = existing
    else:
        state = FilterState()
        setattr(sys, "_comfy_console_cleanup_state", state)

    if not getattr(sys.stdout, "_console_cleanup_proxy", False):
        sys.stdout = FilteringStream(sys.stdout, state)
    if not getattr(sys.stderr, "_console_cleanup_proxy", False):
        sys.stderr = FilteringStream(sys.stderr, state)
    return state


def get_state() -> FilterState:
    state = getattr(sys, "_comfy_console_cleanup_state", None)
    if state is None or not hasattr(state, "config") or not hasattr(state, "update"):
        state = install_filter()
    return state
