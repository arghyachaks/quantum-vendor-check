"""The Deep Agents stream mapper turns LangGraph items into transparent events (no LangChain needed to test)."""
from types import SimpleNamespace as NS

from qvc.stream import Mapper


def ai(mid, calls=None, content=""):
    return NS(type="ai", id=mid, tool_calls=calls or [], content=content, usage_metadata={"input_tokens": 3, "output_tokens": 2})


def tool(cid, content="ok"):
    return NS(type="tool", tool_call_id=cid, content=content, status="success")


def test_plan_tools_subagents_answer():
    m = Mapper()
    ev = m.feed((), "updates", {"model": {"messages": [ai("a1", [{"id": "c1", "name": "share_thinking",
          "args": {"summary": "Assess it", "plan": "Start | Scan | Review"}}])]}})
    assert [e["type"] for e in ev] == ["step", "thinking", "todos"]
    ev = m.feed((), "updates", {"model": {"messages": [ai("a2", [{"id": "c2", "name": "scan_vendor", "args": {}},
          {"id": "c3", "name": "task", "args": {"subagent_type": "document-analyst", "description": "locate"}}])]}})
    assert {e["type"] for e in ev} >= {"task", "subagent"}
    ev = m.feed((), "updates", {"tools": {"messages": [tool("c2", "Scanned 2"), tool("c3", "Locate: 2 answered")]}})
    assert any(e["type"] == "task" and e["status"] == "done" for e in ev)
    assert any(e["type"] == "subagent" and e["status"] == "done" for e in ev)
    ev = m.feed((), "updates", {"model": {"messages": [ai("a3", [], "Score 36/100.")]}})
    assert m.answer == "Score 36/100." and m.subagents == 1 and m.tool_calls == 1


def test_interrupt_becomes_approval():
    m = Mapper()
    intr = NS(id="i1", value={"action_requests": [{"name": "submit_follow_up_email", "args": {"note": "x"}}]})
    ev = m.feed((), "updates", {"__interrupt__": [intr]})
    assert ev[0]["type"] == "approval" and ev[0]["name"] == "submit_follow_up_email"
    assert m.interrupted["count"] == 1
