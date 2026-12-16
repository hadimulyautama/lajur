"""Read-only CPython observer for the existing owned capacity124 factory.

No identity/runtime function, Condition method, connection, timeout or verdict is
replaced. A profiler observes the pinned lease generator and direct Condition
calls. Only numeric timestamps/counts and request-local diagnostic IDs leave it.
"""
import hashlib,itertools,sys,threading,time
from contextlib import contextmanager
from pathlib import Path

POOL_SHA='5c865ccfc65f4c412a97d79092009f6e83ca2ee8'
STREAM_SHA='5ea176b295d5abe5975a05a106c7234e88080ee3'
BOOK_SHA='87123357a393be619aacd55132eb1ad7ace7b63b'

def blob_sha(path):
    value=Path(path).read_bytes()
    return hashlib.sha1(b'blob '+str(len(value)).encode()+b'\0'+value).hexdigest()

class Observer:
    def __init__(self,code,condition,active,trace_get):
        self.code,self.condition,self.active,self.trace_get=code,condition,active,trace_get
        self.wait_code=threading.Condition.wait.__code__
        self.enter_code=threading.Condition.__enter__.__code__
        self.exit_code=threading.Condition.__exit__.__code__
        self.origin=time.perf_counter()
        self.ids=itertools.count(1)
        self.states={};self.by_thread={};self.rows=[];self.snapshots=[];self.errors=[]
        self.enabled=False;self.events=0;self.observed_events=0;self.observer_body_ns=0
    def at(self):return 1000*(time.perf_counter()-self.origin)
    def snapshot(self,kind,state,now):
        self.snapshots.append(dict(t_ms=now,event=kind,lease=state['id'],active=self.active(),
            observed_waiters=sum(bool(s.get('wait_begin') is not None)for s in self.states.values())))
    def profile(self,frame,event,arg):
        if not self.enabled:return
        self.events+=1
        code=frame.f_code
        is_lease=code is self.code
        parent=frame.f_back
        is_condition=code in(self.wait_code,self.enter_code,self.exit_code)and parent is not None and parent.f_code is self.code and frame.f_locals.get('self')is self.condition
        if not(is_lease or is_condition):return
        begin=time.perf_counter_ns()
        self.observed_events+=1
        try:self.observe(frame,event,arg,is_lease,parent)
        except Exception as exc:
            if len(self.errors)<8:self.errors.append(type(exc).__name__)
        finally:self.observer_body_ns+=time.perf_counter_ns()-begin
    def observe(self,frame,event,arg,is_lease,parent):
        key=id(frame if is_lease else parent);now=self.at();thread=threading.get_ident()
        state=self.states.get(key)
        if is_lease:
            if event=='call':
                if state is None:
                    trace=self.trace_get()
                    state=dict(id=next(self.ids),request=(trace or{}).get('request_id'),
                        phase=(trace or{}).get('measurement_phase'),entry_ms=now,wait_ms=0.,wait_count=0,lock_ms=0.,queries=[],ready=False)
                    self.states[key]=state
                    self.by_thread.setdefault(thread,[]).append(key)
                elif state['ready']:
                    state['resume_ms']=now
            elif event=='return'and state is not None:
                if arg is not None:
                    state['ready']=True;state['ready_ms']=now
                    self.snapshot('ready',state,now)
                else:
                    state['end_ms']=now
                    state['acquisition_ms']=(state.get('ready_ms',now)-state['entry_ms'])
                    state['slot_held_ms']=None if 'slot_ms'not in state or'released_ms'not in state else state['released_ms']-state['slot_ms']
                    state['ready_use_ms']=None if 'ready_ms'not in state or'resume_ms'not in state else state['resume_ms']-state['ready_ms']
                    state['post_reserve_ms']=None if 'slot_ms'not in state or'ready_ms'not in state else state['ready_ms']-state['slot_ms']
                    self.rows.append(state);self.states.pop(key)
                    keys=self.by_thread.get(thread,[])
                    if key in keys:keys.remove(key)
            return
        if state is None:return
        if frame.f_code is self.enter_code:
            if event=='call':state['lock_begin']=now
            elif event=='return':
                state['lock_ms']+=now-state.pop('lock_begin',now)
                state['locked_active']=self.active()
        elif frame.f_code is self.wait_code:
            if event=='call':
                state['wait_begin']=now;state['wait_count']+=1
                self.snapshot('wait_begin',state,now)
            elif event=='return':
                state['wait_ms']+=now-state.pop('wait_begin',now)
                state['locked_active']=self.active()
                self.snapshot('wait_end',state,now)
        elif frame.f_code is self.exit_code and event=='call':
            before=state.get('locked_active');after=self.active()
            # __exit__ call occurs while this Condition lock is still held.
            # wait() returns holding it, so each comparison uses a fresh base.
            if before is not None and not state['ready']and'slot_ms'not in state and after==before+1:
                state['slot_ms']=now;self.snapshot('reserved',state,now)
            if before is not None and'slot_ms'in state and after==before-1:
                state['released_ms']=now;self.snapshot('released',state,now)
    def start(self):
        assert sys.getprofile()is None and threading.getprofile()is None,'Existing profiler: do not replace it'
        assert all(t is threading.current_thread()for t in threading.enumerate()),'Cannot observe already-started worker threads on Python3.11'
        self.enabled=True;threading.setprofile(self.profile);sys.setprofile(self.profile)
        return self
    def close(self):
        # Never remove/replace a runtime function or another profiler.
        sys.setprofile(None);threading.setprofile(None);self.enabled=False
    def query_begin(self,query):
        keys=self.by_thread.get(threading.get_ident(),())
        if not keys:return None
        state=self.states.get(keys[-1])
        if state is None:return None
        q=dict(sha256=hashlib.sha256(str(query).encode()).hexdigest(),start_ms=self.at())
        state['queries'].append(q)
        return q
    def query_end(self,q):
        if q is not None:q['end_ms']=self.at();q['ms']=q['end_ms']-q['start_ms']
    def finish(self):
        assert not self.errors,'Observer failed: '+','.join(self.errors)
        assert not self.states,'Lease generator remains active'
        served=[r for r in self.rows if r['ready']]
        assert served and all('slot_ms'in r and'released_ms'in r and'resume_ms'in r for r in served),'Missing served-lease lifecycle'
        assert all(r['wait_ms']>=0 and r['acquisition_ms']>=r['wait_ms']-.01 for r in self.rows),'Invalid timing arithmetic'
        return dict(leases=self.rows,snapshots=self.snapshots,profile_events=self.events,
            observed_profile_events=self.observed_events,observed_callback_body_ms=self.observer_body_ns/1e6,
            complete_lifecycles=len(served),incomplete_acquisitions=len(self.rows)-len(served),
            limits=['Profiler overhead is included; no before/after performance claim',
                'Condition wait includes rescheduling/reacquiring its lock',
                'slot_held covers reservation through ACTIVE decrement; ready_use covers yielded connection read',
                'No credentials, session tokens, user IDs, connection objects or query parameters captured',
                'Unobserved profiler dispatch overhead is not included in callback_body_ms'])

def preflight():
    # Small observer self-check only, not a new application/auth test suite.
    from types import SimpleNamespace
    p=SimpleNamespace(condition=threading.Condition(),active=0)
    @contextmanager
    def sample_lease():
        with p.condition:
            p.condition.wait(.001)
            p.active+=1
        try:yield object()
        finally:
            with p.condition:
                p.active-=1;p.condition.notify()
    observer=Observer(sample_lease.__wrapped__.__code__,p.condition,lambda:p.active,lambda:{'request_id':'observer-selfcheck'})
    observer.start()
    try:
        with sample_lease():
            q=observer.query_begin('SELECT 1');observer.query_end(q)
    finally:observer.close()
    result=observer.finish();row=result['leases'][0]
    assert len(result['leases'])==1 and row['wait_count']==1 and row['wait_ms']>0
    assert row['slot_ms']<=row['ready_ms']<=row['resume_ms']<=row['released_ms']<=row['end_ms']
    assert row['queries'][0]['start_ms']>=row['ready_ms']and row['queries'][0]['end_ms']<=row['resume_ms']
    assert p.active==0 and sys.getprofile()is None and threading.getprofile()is None
    return dict(observer_lifecycle=True,wait_measured=True,slot_vs_ready_split=True,restored_profiler=True)

def bind(pool,stream,trace_get):
    assert blob_sha(pool.__file__)==POOL_SHA,'Identity pool source differs from Beta127'
    assert blob_sha(stream.__file__)==STREAM_SHA,'Identity reader source differs from Beta127'
    assert pool._LIMIT==2 and pool._WAIT_SECONDS==3.0,'Do not alter pool controls'
    return Observer(pool.lease.__wrapped__.__code__,pool._CONDITION,lambda:pool._ACTIVE,trace_get)
