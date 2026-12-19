"""Private QA-only timing observer. No application imports or configuration changes."""
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import os
from pathlib import Path
import sys
import threading
import time

@dataclass
class Node:
    ident: int
    parent: int | None
    kind: str
    start: int
    cpu_start: int
    thread: int
    end: int | None = None
    cpu_ns: int | None = None

class Observer:
    def __init__(self, clock=time.perf_counter_ns, cpu=time.thread_time_ns, limit=4096):
        self.clock, self.cpu, self.limit = clock, cpu, limit
        self.nodes = {}
        self.invalid = []
        self.counts = {}
        self._stack = ContextVar("qa_observer_stack", default=())
        self._lock = threading.RLock()
        self._next = 0

    def flag(self, reason):
        with self._lock:
            if reason not in self.invalid:
                self.invalid.append(reason)

    def count(self, name, amount=1):
        with self._lock:
            self.counts[name] = self.counts.get(name, 0) + amount

    def begin(self, kind):
        with self._lock:
            if len(self.nodes) >= self.limit:
                self.flag("node_limit")
                return None
            self._next += 1
            ident = self._next
            stack = self._stack.get()
            self.nodes[ident] = Node(ident, stack[-1] if stack else None, kind,
                                     self.clock(), self.cpu(), threading.get_ident())
            return ident

    def end(self, ident):
        if ident is None:
            return
        with self._lock:
            n = self.nodes[ident]
            if n.end is not None:
                self.flag("duplicate_end")
                return
            n.end = self.clock()
            if n.thread == threading.get_ident():
                n.cpu_ns = self.cpu() - n.cpu_start
            else:
                self.flag("span_crossed_thread")
            if n.end < n.start or (n.cpu_ns is not None and n.cpu_ns < 0):
                self.flag("negative_clock")

    @contextmanager
    def span(self, kind):
        ident = self.begin(kind)
        if ident is None:
            yield None
            return
        token = self._stack.set(self._stack.get() + (ident,))
        try:
            yield ident
        except BaseException as exc:
            self.count("error_class." + type(exc).__name__)
            raise
        finally:
            self.end(ident)
            self._stack.reset(token)

    def report(self, root):
        """Exclusive wall partition. Concurrent leaves are explicitly ambiguous."""
        with self._lock:
            nodes = dict(self.nodes)
            flags = list(self.invalid)
            counts = dict(self.counts)
        r = nodes[root]
        if r.end is None:
            raise ValueError("root must be closed")
        def descends(n):
            seen = set()
            while n.ident != root:
                if n.ident in seen or n.parent not in nodes:
                    return False
                seen.add(n.ident)
                n = nodes[n.parent]
            return True
        selected = [n for n in nodes.values() if descends(n)]
        if any(n.end is None for n in selected):
            flags.append("unclosed_span")
        selected = [n for n in selected if n.end is not None]
        points = sorted({r.start, r.end} | {
            p for n in selected for p in (max(r.start, n.start), min(r.end, n.end))
            if r.start <= p <= r.end})
        totals = {}
        for a, b in zip(points, points[1:]):
            if a == b:
                continue
            active = [n for n in selected if n.start <= a and n.end >= b]
            parents = {n.parent for n in active}
            leaves = [n for n in active if n.ident not in parents]
            if not leaves:
                kind = "unclassified"
            elif len(leaves) > 1:
                kind = "parallel_overlap"
            elif leaves[0].ident == root:
                kind = "unclassified"
            else:
                kind = leaves[0].kind
            totals[kind] = totals.get(kind, 0) + b - a
        return {
            "wall_ns": r.end - r.start, "exclusive_wall_ns": totals,
            "partition_ns": sum(totals.values()),
            "spans": [{"id": n.ident, "parent": n.parent, "kind": n.kind,
                       "wall_ns": n.end - n.start, "thread_cpu_ns": n.cpu_ns}
                      for n in selected],
            "invalid": flags, "counts": counts,
            "notes": ["Nested wall spans must not be added.",
                      "Per-span CPU is overlapping, not a phase CPU total."]}

@contextmanager
def qualified_waits(observer, caller_codes, event_cap=20000):
    """Observe Event.wait only during an explicit QA acquisition.

    Caller code objects must come from an approved fixture manifest. No locals,
    SQL, arguments, private tickets or application source are inspected.
    """
    if not caller_codes:
        observer.flag("wait_caller_allowlist_unavailable")
        yield
        return
    prior = sys.getprofile()
    if prior is not None:
        observer.flag("wait_observer_unavailable_existing_profiler")
        yield
        return
    opened = {}
    dispatched = 0
    wait_code = threading.Event.wait.__code__

    def profile(frame, event, arg):
        nonlocal dispatched
        dispatched += 1
        if dispatched > event_cap:
            observer.flag("profile_event_cap")
            sys.setprofile(None)
            return
        try:
            if frame.f_code is wait_code:
                if event == "call" and frame.f_back is not None and frame.f_back.f_code in caller_codes:
                    opened[id(frame)] = observer.begin("lease.qualified_event_wait")
                elif event == "return" and id(frame) in opened:
                    observer.end(opened.pop(id(frame)))
        except Exception:
            observer.flag("profile_observation_error")
            sys.setprofile(None)
    sys.setprofile(profile)
    try:
        yield
    finally:
        current = sys.getprofile()
        if current is profile:
            sys.setprofile(prior)
        elif current is not None:
            observer.flag("profile_replaced")
        for ident in opened.values():
            observer.end(ident)
            observer.flag("profile_incomplete_wait")
        observer.count("profile_dispatches", dispatched)

class Lease:
    """Pass-through CM: acquisition/setup/wait/use/release remain distinct."""
    def __init__(self, cm, observer, caller_codes=(), event_cap=20000):
        self.cm, self.o, self.codes, self.cap = cm, observer, frozenset(caller_codes), event_cap
        self.use = None

    def __enter__(self):
        with self.o.span("lease.acquire"):
            with qualified_waits(self.o, self.codes, self.cap):
                value = self.cm.__enter__()
        self.use = self.o.span("lease.ready_use")
        self.use.__enter__()
        return value

    def __exit__(self, typ, value, tb):
        self.use.__exit__(None, None, None)
        with self.o.span("lease.release"):
            return self.cm.__exit__(typ, value, tb)

def connect(observer, factory, *args, **kwargs):
    with observer.span("connection.setup"):
        return factory(*args, **kwargs)

class Cursor:
    def __init__(self, raw, observer):
        self.raw, self.o = raw, observer

    def __getattr__(self, name):
        return getattr(self.raw, name)

    def execute(self, *args, **kwargs):
        with self.o.span("sql.execute"):
            result = self.raw.execute(*args, **kwargs)
        return self if result is self.raw else result

    def _fetch(self, name, *args, **kwargs):
        with self.o.span("sql.fetch_decode"):
            result = getattr(self.raw, name)(*args, **kwargs)
        if name == "fetchone":
            self.o.count("rows_fetched", int(result is not None))
        elif isinstance(result, (list, tuple)):
            self.o.count("rows_fetched", len(result))
        else:
            self.o.flag("fetch_count_unavailable")
        return result

    def fetchone(self, *args, **kwargs):
        return self._fetch("fetchone", *args, **kwargs)

    def fetchmany(self, *args, **kwargs):
        return self._fetch("fetchmany", *args, **kwargs)

    def fetchall(self, *args, **kwargs):
        return self._fetch("fetchall", *args, **kwargs)

    def __iter__(self):
        self.o.flag("cursor_iteration_unobserved")
        return iter(self.raw)

    def __enter__(self):
        value = self.raw.__enter__()
        if value is not self.raw:
            self.o.flag("cursor_cm_returns_different_object")
            return value
        return self

    def __exit__(self, *args):
        return self.raw.__exit__(*args)

def proc_stat(pid):
    """Read only an explicitly supplied PID. No enumeration/environ/cmdline."""
    raw = Path("/proc", str(int(pid)), "stat").read_text()
    fields = raw[raw.rfind(")") + 2:].split()
    return {"start_ticks": int(fields[19]),
            "user_ticks": int(fields[11]), "system_ticks": int(fields[12])}

def sample_owned(manifest):
    """Manifest entries: pid, start_ticks, role. Caller attests fixture ownership."""
    out = []
    for entry in manifest:
        if entry["role"] not in {"python", "postgresql", "synthetic_child"}:
            raise ValueError("unsupported process role")
        try:
            stat = proc_stat(entry["pid"])
            if stat["start_ticks"] != entry["start_ticks"]:
                raise ValueError("pid_reused")
            out.append({"pid": entry["pid"], "role": entry["role"], **stat, "valid": True})
        except (OSError, ValueError) as exc:
            out.append({"pid": entry["pid"], "role": entry["role"], "valid": False,
                        "error_class": type(exc).__name__})
    return out

def cpu_delta(before, after):
    index = {(x["pid"], x["role"]): x for x in before}
    totals, incomplete = {}, []
    ticks = os.sysconf("SC_CLK_TCK")
    for a in after:
        key = (a["pid"], a["role"])
        b = index.pop(key, None)
        if not b or not a["valid"] or not b["valid"] or a["start_ticks"] != b["start_ticks"]:
            incomplete.append(list(key))
            continue
        delta = a["user_ticks"] + a["system_ticks"] - b["user_ticks"] - b["system_ticks"]
        if delta < 0:
            incomplete.append(list(key))
            continue
        totals[a["role"]] = totals.get(a["role"], 0) + delta / ticks
    incomplete.extend([list(k) for k in index])
    return {"cpu_seconds_by_role": totals, "incomplete": incomplete,
            "note": "Python includes the client when colocated; exited PIDs are incomplete, not zero."}
