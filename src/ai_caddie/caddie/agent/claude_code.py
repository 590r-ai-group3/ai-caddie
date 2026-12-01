"""The prototype's single-agent caddie on your Claude subscription, as the web UI runs it, but recorded.

Same thing ui/server.py's ClaudeCodeChat does (`claude -p "/caddie <question>"`, resumed session
for follow-ups, only the tool command allowed), with --output-format stream-json so every model
call and every tool command can be scored like the other designs.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import threading
import time
from datetime import datetime, timezone
from typing import Any

from ..llm import claude_binary, claude_env
from ..tracing import record_llm
from .loop import AgentReply, CallRecord, ToolRecord

CLI = "uv run python -m ai_caddie.caddie.agent.cli"
_CALL = re.compile(r"ai_caddie\.caddie\.agent\.cli\s+(\w+)((?:\s+(?!&|;|\|)\S+)*)")
_FLAGS = {"--hole": "hole", "--yards-out": "yards_out", "--offset": "offset_yards", "--lat": "lat", "--lon": "lon",
          "--club": "club", "--config": "config"}


def parse_tool_calls(command: str) -> list[tuple[str, dict[str, Any]]]:
    """`uv run python -m ai_caddie.caddie.agent.cli shot --hole 4 --yards-out 150` -> [("shot", {...})].
    A command can hold several calls (joined with &, ;, &&)."""
    out = []
    for m in _CALL.finditer(command):
        name, rest = m.group(1), m.group(2)
        try:
            words = shlex.split(rest)
        except ValueError:
            words = rest.split()
        args: dict[str, Any] = {}
        i = 0
        while i < len(words):
            w = words[i]
            if w == "--refresh":
                args["refresh"] = True
            elif w in _FLAGS and i + 1 < len(words):
                v: Any = words[i + 1].rstrip(";&|")  # "--club 8i; wait": the separator isn't part of it
                if _FLAGS[w] in {"yards_out", "offset_yards", "lat", "lon"}:
                    try:
                        v = float(v)
                    except ValueError:
                        pass
                args[_FLAGS[w]] = v
                i += 1
            i += 1
        out.append((name, args))
    return out


class ClaudeCodeAgent:
    """One conversation with /caddie through Claude Code; ask() returns an AgentReply like ToolAgent's."""

    def __init__(self, repo: str, model: str | None = None, timeout_s: float = 600.0) -> None:
        self.repo = repo
        self.model = model
        self.timeout_s = timeout_s
        self.session_id: str | None = None

    def reset(self) -> None:
        self.session_id = None

    def ask(self, text: str) -> AgentReply:
        cmd = [claude_binary(), "-p", f"/caddie {text}", "--output-format", "stream-json", "--verbose",
               "--allowedTools", f"Bash({CLI} *)"]
        if self.model:
            cmd += ["--model", self.model]
        if self.session_id:
            cmd += ["--resume", self.session_id]
        reply = AgentReply(text="")
        t0 = time.perf_counter()
        last_t = datetime.now(timezone.utc)  # the first model call starts with the process
        try:
            lines = _run_timed(cmd, self.repo, self.timeout_s)
        except subprocess.TimeoutExpired:
            reply.error = f"Claude Code timed out after {self.timeout_s:.0f}s"
            return reply
        calls: dict[str, list[tuple[str, dict[str, Any]]]] = {}  # tool_use id -> parsed caddie calls
        usage_by_msg: dict[str, dict[str, Any]] = {}
        msgs: dict[str, dict[str, Any]] = {}  # message id -> {"start", "end", "blocks", "model", "inputs"}
        pending: list[Any] = [{"role": "user", "content": f"/caddie {text}"}]  # what the next model call sees
        result: dict[str, Any] | None = None
        stderr = ""
        for when, line in lines:
            if when is None:
                stderr = line
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "assistant":
                m = e["message"]
                mid = m.get("id", str(len(usage_by_msg)))
                usage_by_msg[mid] = m.get("usage") or {}  # last chunk wins
                rec = msgs.setdefault(mid, {"start": last_t, "blocks": [], "model": m.get("model"),
                                            "inputs": pending})
                pending = []
                rec["end"] = when
                last_t = when
                rec["blocks"] += m.get("content") or []
                for b in m.get("content") or []:
                    if b.get("type") == "tool_use":
                        calls[b["id"]] = parse_tool_calls((b.get("input") or {}).get("command", ""))
            elif e.get("type") == "user":
                content = e["message"].get("content")
                for b in content if isinstance(content, list) else []:
                    if b.get("type") != "tool_result":
                        continue
                    c = b.get("content")
                    out = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                    pending.append({"role": "tool", "content": out})
                    for name, args in calls.get(b.get("tool_use_id"), []):
                        err = bool(b.get("is_error")) or not out.lstrip().startswith("{")
                        reply.tools.append(ToolRecord(name, args, out, err))
                last_t = when  # the next model call starts once its tool results are back
            elif e.get("type") == "result":
                result = e
        _trace_calls(msgs, usage_by_msg)
        proc_out = stderr
        secs = time.perf_counter() - t0
        for u in usage_by_msg.values():
            inp = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
                  (u.get("cache_creation_input_tokens") or 0)
            reply.calls.append(CallRecord("agent", int(inp), int(u.get("output_tokens") or 0), secs / max(1, len(usage_by_msg))))
        if result is None:
            reply.error = f"Claude Code failed: {proc_out.strip()[:300]}"
            return reply
        self.session_id = result.get("session_id") or self.session_id
        if result.get("is_error"):
            reply.error = f"Claude Code error: {result.get('result') or result.get('subtype')}"
        reply.text = (result.get("result") or "").strip()
        return reply


def _run_timed(cmd: list[str], cwd: str, timeout_s: float) -> list[tuple[datetime | None, str]]:
    """Run the command, timestamping each stdout line as it arrives (so traced model calls get real
    start/end times). The last item is (None, stderr)."""
    proc = subprocess.Popen(cmd, cwd=cwd, env=claude_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, text=True)
    timer = threading.Timer(timeout_s, proc.kill)
    timer.start()
    err: list[str] = []
    drain = threading.Thread(target=lambda: err.append(proc.stderr.read()), daemon=True)  # type: ignore[union-attr]
    drain.start()
    try:
        out = [(datetime.now(timezone.utc), line) for line in proc.stdout]  # type: ignore[union-attr]
        proc.wait()
    finally:
        timed_out = not timer.is_alive()
        timer.cancel()
    drain.join(5)
    if timed_out and proc.returncode not in (0, None):
        raise subprocess.TimeoutExpired(cmd, timeout_s)
    return [*out, (None, "".join(err))]


def _trace_calls(msgs: dict[str, dict[str, Any]], usage: dict[str, dict[str, Any]]) -> None:
    """Each model call Claude Code made, as an llm run in LangSmith (no-op when tracing is off)."""
    for mid, m in msgs.items():
        u = usage.get(mid) or {}
        inp = int((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                  + (u.get("cache_creation_input_tokens") or 0))
        out = int(u.get("output_tokens") or 0)
        blocks = m["blocks"]
        record_llm(
            f"claude-code:{m.get('model') or 'default'}",
            inputs={"messages": m["inputs"]},
            outputs={"role": "assistant",
                     "content": "".join(b.get("text", "") for b in blocks if b.get("type") == "text"),
                     "tool_calls": [{"name": b.get("name"), "args": b.get("input")} for b in blocks
                                    if b.get("type") == "tool_use"],
                     "usage_metadata": {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}},
            start=m["start"], end=m.get("end", m["start"]),
            metadata={"ls_provider": "anthropic", "ls_model_name": m.get("model") or "default",
                      "via": "claude-code subscription"},
        )
