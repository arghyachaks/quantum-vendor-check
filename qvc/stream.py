"""Stream mapping for LangChain Deep Agents (ported from ufme's agent harness).

Turns LangGraph `(namespace, mode, data)` stream items into transparent events:
run, thinking, todos, task, subagent, token, step, answer, approval, usage, error, done.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any


def share_thinking(summary: str, plan: str = "") -> str:
    """Call this tool FIRST, once. summary: one or two plain sentences on how you understand the request and how
    you will handle it. plan: 2 to 6 short steps separated by ' | ', e.g.
    "Start the assessment | Scan the endpoints | Review documents by phase | Compare and score | Ask approval"."""
    return "noted. Now carry out the plan with the tools."


def subagent_cap(limit: int) -> Any:
    """Middleware: at most `limit` sub-agents started in one model turn (parallel fan-out cap)."""
    return call_cap("task", limit, "qvc_subagent_cap")


def call_cap(tool: str, limit: int, label: str) -> Any:
    """Middleware: at most `limit` calls of `tool` in one model turn; extra ones are dropped before they run.
    Used for sub-agents (fan-out) and for proposals (a person reviews one proposal at a time)."""
    from langchain.agents.middleware import AgentMiddleware
    from langchain_core.messages import AIMessage

    class CallCap(AgentMiddleware):  # type: ignore[misc]
        name = label

        def after_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
            msgs = state.get("messages") or []
            last = msgs[-1] if msgs else None
            if not isinstance(last, AIMessage) or not last.tool_calls:
                return None
            kept, started = [], 0
            for c in last.tool_calls:
                if c.get("name") == tool:
                    started += 1
                    if started > limit:
                        continue
                kept.append(c)
            if len(kept) == len(last.tool_calls):
                return None
            return {"messages": [last.model_copy(update={"tool_calls": kept})]}

    return CallCap()


PLAN_NUDGE = "\n\n(Before anything else, call the share_thinking tool with your summary and plan.)"


def plan_first() -> Any:
    """Middleware: on the first model call of a run, remind the model to share its thinking and plan first.
    Small local models sometimes skip it; the reminder is added to the request only, never stored."""
    from langchain.agents.middleware import AgentMiddleware
    from langchain_core.messages import AIMessage, HumanMessage

    class PlanFirst(AgentMiddleware):  # type: ignore[misc]
        name = "qvc_plan_first"

        def wrap_model_call(self, request: Any, handler: Any) -> Any:
            msgs = list(getattr(request, "messages", []) or [])
            planned = any(
                isinstance(m, AIMessage)
                and any(c.get("name") == "share_thinking" for c in m.tool_calls or [])
                for m in msgs
            )
            if planned or not msgs or not isinstance(msgs[-1], HumanMessage):
                return handler(request)
            last = msgs[-1]
            text = last.content if isinstance(last.content, str) else ""
            msgs[-1] = last.model_copy(update={"content": text + PLAN_NUDGE})
            try:
                request = request.override(messages=msgs)
            except AttributeError:
                request.messages = msgs
            return handler(request)

    return PlanFirst()


def line(obj: dict[str, Any]) -> str:
    return json.dumps(obj, default=str) + "\n"


def _messages(update: Any) -> list[Any]:
    if not isinstance(update, dict):
        return []
    msgs = update.get("messages") or []
    msgs = getattr(msgs, "value", msgs)  # langgraph Overwrite
    return list(msgs) if isinstance(msgs, list | tuple) else []


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return ""


@dataclass
class Mapper:
    """Converts LangGraph `(namespace, mode, data)` stream items into harness events. Pure: easy to test."""

    seen_calls: set[str] = field(default_factory=set)
    done_calls: set[str] = field(default_factory=set)
    seen_msgs: set[str] = field(default_factory=set)
    call_names: dict[str, str] = field(default_factory=dict)
    last_todos: str = ""
    own_todos: bool = False  # the agent maintains its to-do list with write_todos
    plan: list[str] = field(default_factory=list)  # the plan it shared up front
    answer: str = ""
    interrupted: dict[str, Any] | None = None  # the action waiting for a person
    tokens_in: int = 0
    tokens_out: int = 0
    tool_calls: int = 0
    subagents: int = 0

    def feed(self, ns: tuple[str, ...], mode: str, data: Any) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        top = len(ns) == 0
        who = "supervisor" if top else ns[-1].split(":")[0]
        if mode == "messages":
            chunk, _meta = data
            text = _text(getattr(chunk, "content", ""))
            if top and text and getattr(chunk, "type", "") in ("AIMessageChunk", "ai"):
                out.append({"type": "token", "msg": getattr(chunk, "id", None), "text": text})
            return out
        if mode != "updates" or not isinstance(data, dict):
            return out
        if top and "__interrupt__" in data:
            out += self._interrupt(data["__interrupt__"])
        for key, update in data.items():
            if key == "__interrupt__":
                continue
            if isinstance(update, dict) and "todos" in update:
                out += self._todos(update.get("todos"))
            for m in _messages(update):
                out += self._message(m, top, who)
        return out

    def _interrupt(self, items: Any) -> list[dict[str, Any]]:
        """A pause for a person. If the model asked for several actions at once, the person reviews the first;
        the others are declined as "one at a time" when the decision is sent (see investigator.decide)."""
        reqs: list[dict[str, Any]] = []
        first_id = ""
        for it in items or ():
            value = getattr(it, "value", it)
            if isinstance(value, dict):
                reqs += value.get("action_requests") or []
                first_id = first_id or str(getattr(it, "id", ""))
        if not reqs:
            return []
        r = reqs[0]
        pending = {"name": r.get("name"), "args": r.get("args") or {}, "description": r.get("description")}
        self.interrupted = {**pending, "count": len(reqs)}
        return [{"type": "approval", "id": first_id, **pending, "allowed": ["approve", "edit", "reject"]}]

    def progress(self, done: int) -> list[dict[str, Any]]:
        """To-do statuses for a plan shared up front (models that don't maintain write_todos themselves):
        the first `done` steps completed, the next one in progress."""
        if self.own_todos or not self.plan:
            return []
        done = min(done, len(self.plan))
        items = [
            {"content": c, "status": "completed" if i < done else "in_progress" if i == done else "pending"}
            for i, c in enumerate(self.plan)
        ]
        return self._todos(items)

    def _todos(self, todos: Any) -> list[dict[str, Any]]:
        items = [
            {"content": t.get("content", ""), "status": t.get("status", "pending")}
            for t in (todos or [])
            if isinstance(t, dict)
        ]
        key = json.dumps(items)
        if not items or key == self.last_todos:
            return []
        self.last_todos = key
        return [{"type": "todos", "items": items}]

    def _message(self, m: Any, top: bool, who: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        kind = getattr(m, "type", "")
        mid = getattr(m, "id", None) or str(id(m))
        if kind == "ai":
            if mid in self.seen_msgs:
                return out
            self.seen_msgs.add(mid)
            usage = getattr(m, "usage_metadata", None) or {}
            self.tokens_in += int(usage.get("input_tokens", 0) or 0)
            self.tokens_out += int(usage.get("output_tokens", 0) or 0)
            calls = getattr(m, "tool_calls", None) or []
            if calls and top:
                out.append({"type": "step", "msg": getattr(m, "id", None)})
            if not calls and top:
                text = _text(m.content).strip()
                if text:
                    self.answer = text
                    out += self.progress(len(self.plan))
            for c in calls:
                cid = c.get("id") or f"{mid}:{len(self.seen_calls)}"
                if cid in self.seen_calls:
                    continue
                self.seen_calls.add(cid)
                name, args = c.get("name", ""), c.get("args") or {}
                self.call_names[cid] = name
                if name == "write_todos":
                    self.own_todos = True
                    out += self._todos(args.get("todos"))
                elif name == "share_thinking":
                    out.append({"type": "thinking", "text": str(args.get("summary", ""))[:600], "agent": who})
                    if top and not self.own_todos and not self.plan:
                        raw = args.get("plan") or []
                        steps = raw if isinstance(raw, list) else re.split(r"\s*(?:\||\n|;)\s*", str(raw))
                        self.plan = [str(x).strip(" -•")[:160] for x in steps if str(x).strip(" -•")][:6]
                        out += self.progress(0)
                elif name == "task":
                    self.subagents += 1
                    out.append(
                        {
                            "type": "subagent",
                            "id": cid,
                            "kind": args.get("subagent_type", "general-purpose"),
                            "brief": str(args.get("description", ""))[:400],
                            "status": "running",
                        }
                    )
                else:
                    self.tool_calls += 1
                    out.append(
                        {
                            "type": "task",
                            "id": cid,
                            "name": name,
                            "args": args,
                            "agent": who,
                            "status": "running",
                        }
                    )
        elif kind == "tool":
            cid = getattr(m, "tool_call_id", None)
            if not cid or cid in self.done_calls or cid not in self.call_names:
                return out
            self.done_calls.add(cid)
            name = self.call_names[cid]
            if name in ("write_todos", "share_thinking"):
                return out
            status = "error" if getattr(m, "status", "success") == "error" else "done"
            if top and self.plan and not self.own_todos:
                finished = sum(
                    1
                    for c in self.done_calls
                    if self.call_names.get(c) not in ("write_todos", "share_thinking")
                )
                out += self.progress(min(finished, len(self.plan) - 1))
            summary = _text(m.content)[:280]
            out.append(
                {
                    "type": "subagent" if name == "task" else "task",
                    "id": cid,
                    "status": status,
                    "summary": summary,
                }
            )
        return out


