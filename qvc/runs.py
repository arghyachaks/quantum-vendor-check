"""Background runs: the agent works in a worker thread, independent of any browser connection.

Designed for runs that last hours (hundreds of documents, many vendors, slow local models):
- a run never depends on the HTTP request that started it: closing the tab, sleep or a dropped network does not stop it;
- every event is numbered and appended to data/runs/<run>.ndjson; any client can attach and replay from any point
  (GET /api/threads/<id>/runs/<run>/events?after=N), so a refreshed page or a second device sees the same run;
- heartbeats keep idle connections open through proxies; progress events report long steps;
- the conversation is saved as the run progresses, so a crash or restart loses at most a few seconds;
- a run can be stopped; runs left 'running' by a restart are marked interrupted and can be continued;
- a global limit on parallel runs, and a wall-clock limit per run.
"""
from __future__ import annotations

import json
import os
import threading
import time
import traceback
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

from . import threads

DIR = threads.BASE / "runs"
MAX_PARALLEL = int(os.environ.get("QVC_MAX_RUNS", "3"))
MAX_HOURS = float(os.environ.get("QVC_MAX_RUN_HOURS", "12"))
HEARTBEAT = float(os.environ.get("QVC_HEARTBEAT_SECONDS", "15"))
SAVE_EVERY = float(os.environ.get("QVC_SAVE_SECONDS", "5"))

_slots = threading.BoundedSemaphore(MAX_PARALLEL)
_runs: dict[str, "Run"] = {}
_lock = threading.Lock()


class Cancelled(Exception):
    pass


class Run:
    def __init__(self, thread_id: str, kind: str):
        self.id = uuid.uuid4().hex[:12]
        self.thread_id = thread_id
        self.kind = kind
        self.status = "queued"
        self.started = time.time()
        self.ended: float | None = None
        self.events: list[dict] = []
        self.cond = threading.Condition()
        self.cancel = threading.Event()
        DIR.mkdir(parents=True, exist_ok=True)
        self.log = (DIR / f"{self.id}.ndjson").open("a", encoding="utf-8")

    # ---- writing ----
    def emit(self, ev: dict) -> dict:
        with self.cond:
            ev = {**ev, "seq": len(self.events)}
            self.events.append(ev)
            if ev.get("type") != "token":
                self.log.write(json.dumps(ev, default=str) + "\n")
                self.log.flush()
            self.cond.notify_all()
        return ev

    def finish(self, status: str) -> None:
        with self.cond:
            self.status = status
            self.ended = time.time()
            self.cond.notify_all()
        try:
            self.log.close()
        except OSError:
            pass

    @property
    def active(self) -> bool:
        return self.status in ("queued", "running")

    def info(self) -> dict:
        return {"id": self.id, "status": self.status, "kind": self.kind, "started": self.started, "ended": self.ended,
                "events": len(self.events), "seconds": int((self.ended or time.time()) - self.started)}

    # ---- reading ----
    def follow(self, after: int = 0) -> Iterator[dict]:
        """Yield events with seq >= after as they arrive; heartbeats while idle; stop when the run has ended."""
        i = max(0, after)
        while True:
            with self.cond:
                if i >= len(self.events) and self.active:
                    self.cond.wait(HEARTBEAT)
                batch = self.events[i:]
                ended = not self.active
            if batch:
                i += len(batch)
                yield from batch
            elif ended:
                return
            else:
                yield {"type": "heartbeat", "run": self.id, "status": self.status, "seconds": int(time.time() - self.started)}
            if ended and i >= len(self.events):
                return


def get(run_id: str) -> Run | None:
    return _runs.get(run_id)


def active_for(thread_id: str) -> Run | None:
    with _lock:
        return next((r for r in _runs.values() if r.thread_id == thread_id and r.active), None)


def start(t: dict, kind: str, work: Callable[[Run], Iterator[dict]], on_event: Callable[[Run, dict], None],
          on_end: Callable[[Run, str], None]) -> Run:
    """Start `work` in a worker thread. on_event sees every event (to update the conversation); on_end runs last."""
    with _lock:
        if any(r.thread_id == t["id"] and r.active for r in _runs.values()):
            raise ValueError("this conversation is already working; wait for it or press Stop")
        run = Run(t["id"], kind)
        _runs[run.id] = run

    def body():
        status = "done"
        if not _slots.acquire(blocking=False):
            run.emit({"type": "thinking", "text": f"Waiting for a free slot ({MAX_PARALLEL} runs at a time)…"})
            while not _slots.acquire(timeout=HEARTBEAT):
                if run.cancel.is_set():
                    run.finish("cancelled")
                    on_end(run, "cancelled")
                    return
        run.status = "running"
        last_save = time.monotonic()
        deadline = time.monotonic() + MAX_HOURS * 3600
        gen = work(run)
        try:
            for ev in gen:
                if run.cancel.is_set():
                    raise Cancelled()
                if time.monotonic() > deadline:
                    raise TimeoutError(f"the run reached its {MAX_HOURS:g}-hour limit (QVC_MAX_RUN_HOURS)")
                ev = run.emit(ev)
                on_event(run, ev)
                if time.monotonic() - last_save > SAVE_EVERY or ev.get("type") in ("task", "subagent", "assessment", "paused"):
                    threads.save(t)
                    last_save = time.monotonic()
        except Cancelled:
            status = "cancelled"
            ev = run.emit({"type": "error", "message": "Stopped by you. The work done so far is kept; say “continue” to carry on."})
            on_event(run, ev)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            status = "error"
            ev = run.emit({"type": "error", "message": f"{exc.__class__.__name__}: {str(exc)[:300]}"})
            on_event(run, ev)
        finally:
            try:
                gen.close()
            except Exception:  # noqa: BLE001
                pass
            _slots.release()
            try:
                on_end(run, status)
            finally:
                threads.save(t)
                run.finish(status)

    threading.Thread(target=body, name=f"run-{run.id}", daemon=True).start()
    return run


def stop(thread_id: str) -> bool:
    r = active_for(thread_id)
    if not r:
        return False
    r.cancel.set()
    return True


def replay(run_id: str, after: int = 0) -> list[dict]:
    """Events of a finished run from its log (after a restart)."""
    p = DIR / f"{Path(run_id).name}.ndjson"
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if ev.get("seq", 0) >= after:
            out.append(ev)
    return out


def recover() -> int:
    """At start-up: conversations whose last turn was still running when the server stopped are marked interrupted."""
    n = 0
    for tid in threads.all_ids():
        try:
            t = threads.get(tid)
        except Exception:  # noqa: BLE001
            continue
        if t and t.get("messages") and t["messages"][-1].get("running"):
            m = t["messages"][-1]
            m["running"] = False
            m["interrupted"] = True
            m.setdefault("events", []).append({"type": "error", "message": "The app restarted while this was running. "
                                               "The work done so far is kept; say “continue” to carry on."})
            threads.save(t)
            n += 1
    return n
