"""LangSmith tracing: model calls, tool calls and pipeline stages show up as one tree per conversation.

Off unless LANGSMITH_TRACING=true and LANGSMITH_API_KEY are set (see .env), and then a no-op
everywhere, so the caddie runs the same with or without the `langsmith` package.

    with span("pipeline-3 · approach-4-left", tags=[...], inputs={...}) as run:
        ...                        # nested spans and model calls become its children
        run.end(outputs={...})     # optional; `run` is None when tracing is off
"""
from __future__ import annotations

import functools
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

def _default_project() -> str:
    """LANGSMITH_PROJECT, else "<LANGSMITH_AGENT_ID>-<LANGSMITH_AGENT_ENVIRONMENT>" (e.g. ai-caddie-local)."""
    agent = os.environ.get("LANGSMITH_AGENT_ID", "ai-caddie")
    env = os.environ.get("LANGSMITH_AGENT_ENVIRONMENT")
    return os.environ.get("LANGSMITH_PROJECT") or (f"{agent}-{env}" if env else agent)


DEFAULT_PROJECT = _default_project()


def enabled() -> bool:
    if os.environ.get("LANGSMITH_TRACING", "").lower() != "true" or not os.environ.get("LANGSMITH_API_KEY"):
        return False
    try:
        import langsmith  # noqa: F401
    except ImportError:
        return False
    return True


@contextmanager
def span(name: str, run_type: str = "chain", **kw: Any) -> Iterator[Any]:
    """A LangSmith run (chain, tool, llm...) nested under whatever span is open; yields None when off."""
    if not enabled():
        yield None
        return
    from langsmith import trace

    with trace(name, run_type, **kw) as run:  # type: ignore[arg-type]
        yield run


def flush() -> None:
    """Send queued traces before the process exits."""
    if enabled():
        from langsmith.run_trees import get_cached_client

        get_cached_client().flush()


def _jsonable(x: Any) -> Any:
    """Anthropic SDK content blocks -> dicts, so the trace shows them instead of reprs."""
    if hasattr(x, "model_dump"):
        return x.model_dump(exclude_none=True)
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    return x


def traced_chat(chat: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator for ChatModel.chat: one "llm" run with the prompt, reply, tool calls and token counts."""

    @functools.wraps(chat)
    def wrapper(self: Any, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
                schema: dict[str, Any] | None = None) -> Any:
        if not enabled():
            return chat(self, system, messages, tools, schema)
        provider, _, model = self.name.partition(":")
        inputs: dict[str, Any] = {"messages": [{"role": "system", "content": system}, *_jsonable(messages)]}
        if tools:
            inputs["tools"] = [t["name"] for t in tools]
        if schema:
            inputs["schema"] = schema
        with span(self.name, "llm", inputs=inputs,
                  metadata={"ls_provider": provider, "ls_model_name": model or "default"}) as run:
            r = chat(self, system, messages, tools, schema)
            run.end(outputs={
                "role": "assistant",
                "content": r.text,
                "tool_calls": [{"name": c.name, "args": c.args} for c in r.tool_calls],
                "stop": r.stop,
                "seconds": round(r.seconds, 2),
                "usage_metadata": {"input_tokens": r.input_tokens, "output_tokens": r.output_tokens,
                                   "total_tokens": r.input_tokens + r.output_tokens},
            })
            return r

    return wrapper


# ---- across processes (the Claude Code single agent runs each tool as its own command) ----

PARENT_ENV = "CADDIE_TRACE_PARENT"


def child_env() -> dict[str, str]:
    """Env vars for a subprocess whose traces belong under the current span: the parent's headers and
    project. With tracing off, or no span open, it turns tracing off there (no stray root traces)."""
    if not enabled():
        return {}
    from langsmith.run_helpers import get_current_run_tree

    run = get_current_run_tree()
    if run is None:
        return {"LANGSMITH_TRACING": "false"}
    import json

    env = {PARENT_ENV: json.dumps(run.to_headers())}
    if run.session_name:  # None when no project is set: the child then uses the default project too
        env["LANGSMITH_PROJECT"] = run.session_name
    return env


@contextmanager
def adopt_parent() -> Iterator[None]:
    """In a subprocess started with child_env(): nest this process's spans under that parent, then flush."""
    headers = os.environ.get(PARENT_ENV)
    if not headers or not enabled():
        yield
        return
    import json

    from langsmith.run_helpers import tracing_context

    try:
        with tracing_context(parent=json.loads(headers), project_name=os.environ.get("LANGSMITH_PROJECT")):
            yield
    finally:
        flush()


def record_llm(name: str, inputs: dict[str, Any], outputs: dict[str, Any], start: Any, end: Any,
               metadata: dict[str, Any] | None = None) -> None:
    """A finished model call (one we only learn about afterwards) as an "llm" child of the current span."""
    if not enabled():
        return
    from langsmith.run_helpers import get_current_run_tree

    parent = get_current_run_tree()
    if parent is None:
        return
    child = parent.create_child(name, "llm", inputs=_jsonable(inputs), start_time=start,
                                extra={"metadata": metadata or {}})
    child.end(outputs=_jsonable(outputs), end_time=end)
    child.post()
