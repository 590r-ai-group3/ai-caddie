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
import time
from typing import Any

from ..llm import claude_binary, claude_env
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
        try:
            proc = subprocess.run(cmd, cwd=self.repo, env=claude_env(), capture_output=True, text=True,
                                  timeout=self.timeout_s, stdin=subprocess.DEVNULL, check=False)
        except subprocess.TimeoutExpired:
            reply.error = f"Claude Code timed out after {self.timeout_s:.0f}s"
            return reply
        calls: dict[str, list[tuple[str, dict[str, Any]]]] = {}  # tool_use id -> parsed caddie calls
        usage_by_msg: dict[str, dict[str, Any]] = {}
        result: dict[str, Any] | None = None
        for line in proc.stdout.splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "assistant":
                m = e["message"]
                usage_by_msg[m.get("id", str(len(usage_by_msg)))] = m.get("usage") or {}  # last chunk wins
                for b in m.get("content") or []:
                    if b.get("type") == "tool_use":
                        calls[b["id"]] = parse_tool_calls((b.get("input") or {}).get("command", ""))
            elif e.get("type") == "user":
                content = e["message"].get("content")
                for b in content if isinstance(content, list) else []:
                    if b.get("type") != "tool_result" or b.get("tool_use_id") not in calls:
                        continue
                    c = b.get("content")
                    out = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                    for name, args in calls[b["tool_use_id"]]:
                        err = bool(b.get("is_error")) or not out.lstrip().startswith("{")
                        reply.tools.append(ToolRecord(name, args, out, err))
            elif e.get("type") == "result":
                result = e
        secs = time.perf_counter() - t0
        for u in usage_by_msg.values():
            inp = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
                  (u.get("cache_creation_input_tokens") or 0)
            reply.calls.append(CallRecord("agent", int(inp), int(u.get("output_tokens") or 0), secs / max(1, len(usage_by_msg))))
        if result is None:
            reply.error = f"Claude Code failed: {(proc.stderr or proc.stdout).strip()[:300]}"
            return reply
        self.session_id = result.get("session_id") or self.session_id
        if result.get("is_error"):
            reply.error = f"Claude Code error: {result.get('result') or result.get('subtype')}"
        reply.text = (result.get("result") or "").strip()
        return reply
