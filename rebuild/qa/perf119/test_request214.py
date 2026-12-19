"""Only the six new adapter contracts; observer149's 29+2 proofs are reused."""
import ast
import asyncio
from urllib.parse import parse_qs, urlsplit
from contextvars import ContextVar
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from observer import Observer
from request214 import CURRENT, ObservedApp, fetch_adapter, phase_cpu

class Clock:
    def __init__(self): self.n = 0
    def __call__(self): self.n += 100; return self.n

class AdapterContracts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="lajur-qa214-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "rebuild/qa/perf119/native_pages.py"
        self.path.parent.mkdir(parents=True)
        self.path.write_text("# Owned synthetic QA wrapper manifest\n")
        self.sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.calls = []
        calls = self.calls
        class RawCursor:
            def fetchone(self): return (7,)
            def fetchall(self): return [(7,), (8,)]
        class Connection:
            def execute(self, *args, **kwargs):
                calls.append((args, kwargs))
                if args == ("RAISE",): raise LookupError("SENSITIVE_QA_ERROR_PAYLOAD_214")
                return RawCursor()
        self.native = SimpleNamespace(__file__=str(self.path), Connection=Connection)
        self.original = Connection.execute
        self.trace = ContextVar("qa214_trace", default=None)

    def adapter(self, sha=None):
        return fetch_adapter(self.native, owned_root=self.root, expected_sha256=sha or self.sha)

    def run_request(self, app):
        async def go():
            trace = {}; token = self.trace.set(trace); sent = []
            async def send(message): sent.append(message)
            try:
                await ObservedApp(app, self.trace.get, lambda: Observer(Clock(), Clock()))(
                    {"type": "http"}, None, send)
                return trace, sent
            finally: self.trace.reset(token)
        return asyncio.run(go())

    def test_execute_fetch_partition_and_arguments_unchanged(self):
        async def app(scope, receive, send):
            with self.adapter():
                self.assertEqual(self.native.Connection().execute("Q", (4,), prepare=True).fetchall(), [(7,), (8,)])
            await send({"type": "http.response.body", "body": b"actual-content", "more_body": False})
        trace, sent = self.run_request(app)
        r = trace["qa214"]
        self.assertEqual(self.calls, [(("Q", (4,)), {"prepare": True})])
        self.assertEqual(r["partition_ns"], r["wall_ns"])
        self.assertEqual(r["counts"]["rows_fetched"], 2)
        self.assertIn("sql.execute", r["exclusive_wall_ns"])
        self.assertIn("sql.fetch_decode", r["exclusive_wall_ns"])
        self.assertEqual(r["invalid"], [])
        self.assertEqual(sent[-1]["body"], b"actual-content")

    def test_http200_error_body_is_not_reclassified_as_success(self):
        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200})
            await send({"type": "http.response.body", "body": b"Data belum dapat ditampilkan.", "more_body": False})
        trace, sent = self.run_request(app)
        self.assertEqual(sent[0]["status"], 200)
        self.assertEqual(sent[1]["body"], b"Data belum dapat ditampilkan.")
        self.assertNotIn("valid", trace["qa214"])
        self.assertNotIn("status", trace["qa214"])

    def test_raises_same_error_restores_patch_without_payload_leak(self):
        seen = {}
        async def app(scope, receive, send):
            with self.adapter():
                self.native.Connection().execute("RAISE")
        async def go():
            token = self.trace.set(seen)
            try:
                with self.assertRaisesRegex(LookupError, "SENSITIVE_QA_ERROR_PAYLOAD_214"):
                    await ObservedApp(app, self.trace.get)({"type":"http"}, None, None)
            finally: self.trace.reset(token)
        asyncio.run(go())
        self.assertIs(self.native.Connection.execute, self.original)
        self.assertIsNone(CURRENT.get())
        self.assertNotIn("SENSITIVE_QA_ERROR_PAYLOAD_214", json.dumps(seen))
        self.assertNotIn("RAISE", json.dumps(seen))
        self.assertEqual(seen["qa214"]["invalid"], [])

    def test_concurrent_requests_keep_separate_observers_and_traces(self):
        async def app(scope, receive, send):
            await asyncio.sleep(0)
            self.native.Connection().execute("Q", (scope["number"],)).fetchone()
        async def go():
            async def one(number):
                trace = {}; token = self.trace.set(trace)
                try:
                    await ObservedApp(app, self.trace.get)({"type":"http","number":number},None,None)
                    return trace
                finally: self.trace.reset(token)
            with self.adapter(): return await asyncio.gather(one(1), one(2))
        rows = asyncio.run(go())
        self.assertEqual([r["qa214"]["counts"]["rows_fetched"] for r in rows], [1,1])
        self.assertTrue(all(r["qa214"]["invalid"] == [] for r in rows))
        self.assertEqual([call[0][1] for call in self.calls], [(1,), (2,)])

    def test_unobserved_request_is_identical_and_absent_wait_cpu_not_zero(self):
        with self.adapter():
            self.assertEqual(self.native.Connection().execute("Q").fetchone(), (7,))
        async def app(scope, receive, send): pass
        trace, _ = self.run_request(app)
        self.assertEqual(trace["qa214"]["lease_wait"]["status"], "UNAVAILABLE")
        self.assertEqual(trace["qa214"]["postgresql_cpu"]["status"], "UNAVAILABLE")
        with phase_cpu() as phase: pass
        self.assertEqual(phase["owned_process_cpu"]["status"], "UNAVAILABLE")
        self.assertNotIn("cpu_seconds_by_role", phase["owned_process_cpu"])

    def test_source_guard_rejects_wrong_hash_before_installing(self):
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            with self.adapter("0"*64): pass
        self.assertIs(self.native.Connection.execute, self.original)


    def test_general_journal_deep_empty_keeps_exact_count_and_route_state(self):
        path = Path(__file__).with_name("capacity124.py")
        names = {"expected_records", "journal_content_complete"}
        definitions = [n for n in ast.parse(path.read_text()).body
                       if isinstance(n, ast.FunctionDef) and n.name in names]
        self.assertEqual({n.name for n in definitions}, names)
        scope = {"urlsplit": urlsplit, "parse_qs": parse_qs}
        exec(compile(ast.Module(body=definitions, type_ignores=[]), str(path), "exec"), scope)
        url = "/jurnal-umum?per_page=20&page=3155"
        expected = scope["expected_records"](url, 20002)
        self.assertEqual(expected, 0)
        valid = scope["journal_content_complete"]
        self.assertTrue(valid(url, expected, 0, "<strong>Belum ada jurnal terposting.</strong>"))
        self.assertFalse(valid(url, expected, 0, "<td>Belum ada jurnal.</td>"))
        self.assertFalse(valid(url, 20, 0, "<strong>Belum ada jurnal terposting.</strong>"))
        self.assertFalse(valid(url, 20, 19, "nineteen real rows"))
        self.assertTrue(valid(url, 20, 20, "twenty real rows"))
        self.assertTrue(valid("/jurnal-manual", 0, 0, "<td>Belum ada jurnal.</td>"))
        self.assertFalse(valid("/jurnal-manual", 0, 0, "<strong>Belum ada jurnal terposting.</strong>"))


    def test_timed_metadata_helper_preserves_call_result_exception_and_cache_api(self):
        from functools import lru_cache
        from request214 import timed_callable
        calls = []
        @lru_cache(maxsize=4)
        def function(value, *, factor=2):
            calls.append((value, factor))
            if value < 0:
                raise LookupError("SENSITIVE_METADATA_SENTINEL")
            return value * factor
        wrapped = timed_callable(function, "metadata.test")
        self.assertEqual(wrapped(3, factor=4), 12)
        observer = Observer(Clock(), Clock())
        marker = CURRENT.set(observer)
        try:
            with observer.span("request") as root:
                self.assertEqual(wrapped(3, factor=4), 12)
                self.assertEqual(wrapped(5), 10)
                with self.assertRaisesRegex(LookupError, "SENSITIVE_METADATA_SENTINEL"):
                    wrapped(-1)
        finally:
            CURRENT.reset(marker)
        report = observer.report(root)
        self.assertEqual(report["partition_ns"], report["wall_ns"])
        self.assertEqual(report["invalid"], [])
        self.assertEqual(calls, [(3, 4), (5, 2), (-1, 2)])
        self.assertEqual(wrapped.cache_info(), function.cache_info())
        self.assertEqual(wrapped.cache_parameters(), function.cache_parameters())
        self.assertNotIn("SENSITIVE_METADATA_SENTINEL", json.dumps(report))
        self.assertEqual(len([s for s in report["spans"] if s["kind"]=="metadata.test"]), 3)

if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AdapterContracts))
    if not result.wasSuccessful(): raise SystemExit(1)
