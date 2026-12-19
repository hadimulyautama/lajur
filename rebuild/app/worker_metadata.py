"""Cohort-scoped async catalogue reads; no result survives the read transaction."""
import asyncio
import copy
from dataclasses import dataclass
from weakref import WeakKeyDictionary
from .health_catalogue import _key

class _Row:
    def __init__(self, row):
        self.row = row
    async def fetchone(self):
        row, self.row = self.row, None
        return copy.deepcopy(row)

class AsyncCatalogue:
    def __init__(self, connection, checks):
        self.connection = connection
        self.allowed = {_key(query, params) for query, params, _ in checks}
        self.allowed.discard(None)
        self.rows = {}
    def __getattr__(self, name):
        return getattr(self.connection, name)
    async def execute(self, query, params=None, **kwargs):
        if not isinstance(query, str) or not query.lstrip().upper().startswith(("SELECT", "WITH")):
            raise ValueError("Catalogue validation may not change session or transaction state")
        key = _key(query, params)
        if kwargs or key not in self.allowed:
            return await self.connection.execute(query, params, **kwargs)
        if key not in self.rows:
            from .catalogue_projection111 import async_fill
            await async_fill(self,key)
        if key not in self.rows:
            cursor = await self.connection.execute(query, params)
            row = await cursor.fetchone()
            if row is None:
                return _Row(None)
            self.rows[key] = copy.deepcopy(row)
        return _Row(self.rows[key])

# A factory denotes one identity connection configuration. No company/actor
# connection, role discovery or business SQL belongs in the allowed catalogue.
_GROUPS = WeakKeyDictionary()

@dataclass
class _Request:
    ready: object
    future: object

class _Batch:
    def __init__(self, loop, factory, checks):
        self.loop, self.factory, self.checks = loop, factory, checks
        self.requests = []
        self.task = None
    async def run(self):
        connection = None
        results = []
        failure = None
        try:
            # Only callers arriving in this event-loop cohort share a snapshot.
            await asyncio.sleep(0)
            groups = _GROUPS.get(self.loop, {})
            if groups.get(self.factory) is self:
                groups.pop(self.factory, None)
            connection = await self.factory()
            await connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            catalogue = AsyncCatalogue(connection, self.checks)
            for request in self.requests:
                if request.future.cancelled():
                    continue
                results.append((request.future, await request.ready(catalogue)))
        except BaseException as error:
            failure = error
        finally:
            groups = _GROUPS.get(self.loop, {})
            if groups.get(self.factory) is self:
                groups.pop(self.factory, None)
            if connection is not None:
                try:
                    await connection.close()
                except BaseException as error:
                    failure = failure or error
            for request in self.requests:
                if request.future.done():
                    continue
                if failure is not None:
                    if isinstance(failure, asyncio.CancelledError):
                        request.future.cancel()
                    else:
                        request.future.set_exception(failure)
                else:
                    value = next(value for future, value in results if future is request.future)
                    request.future.set_result(value)
            # Release cached catalogue rows and callbacks with this batch.
            self.requests.clear()

async def ready(validator, factory, checks):
    """Run every validator, coalescing only exact catalogue rows in one RR tx."""
    loop = asyncio.get_running_loop()
    groups = _GROUPS.setdefault(loop, {})
    batch = groups.get(factory)
    if batch is None:
        batch = _Batch(loop, factory, tuple(checks))
        groups[factory] = batch
    future = loop.create_future()
    batch.requests.append(_Request(validator, future))
    if batch.task is None:
        batch.task = loop.create_task(batch.run())
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        future.cancel()
        if batch.requests and all(request.future.cancelled() for request in batch.requests):
            batch.task.cancel()
            try:
                await batch.task
            except asyncio.CancelledError:
                pass
        raise
