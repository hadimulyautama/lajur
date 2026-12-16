"""One GENERAL_SQL page-key hypothesis; real owned PG, no auth/control changes."""
import ast,hashlib,json,statistics,time
from pathlib import Path
from uuid import uuid4
BASE=Path('/qa108/src/rebuild/qa/perf119/baseline/jurnal_umum127.py')
def literal(source,name):
    tree=ast.parse(source)
    for node in tree.body:
        if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('Missing pinned SQL literal')
def baseline():return literal(BASE.read_text(),'GENERAL_SQL')
def preflight():
    from app import jurnal_umum as domain
    old=baseline();new=domain.GENERAL_SQL
    current=Path(domain.__file__).read_text()
    assert BASE.read_text().replace(old,'<GENERAL>')==current.replace(new,'<GENERAL>'),'Only GENERAL_SQL may differ'
    assert old!=new and old.count('LIMIT 51 OFFSET %s')==new.count('LIMIT 51 OFFSET %s')==1
    assert hashlib.sha256(old.replace('LIMIT 51','LIMIT 21').encode()).hexdigest()=='9f95d431f272bd6d9d78fb864cf99c87c1ad9fe11854f6f9e0d533e6ccd02ee1'
    assert hashlib.sha256(new.replace('LIMIT 51','LIMIT 21').encode()).hexdigest()=='754d78e37a2ee72adb82a1fc0b5cfa936705fb18cc002ede6101beb6826f5ba3'
    assert 'SELECT id,perusahaan_id,diposting_pada FROM lajur.jurnal'in new
    assert 'ON(j.perusahaan_id,j.id)=(p.perusahaan_id,p.id)'in new
    return dict(only_general_sql=True,baseline_pinned=True,candidate_pinned=True,compound_tenant_join=True)
def statement(sql,size):return sql.replace('LIMIT 51 OFFSET %s','LIMIT '+str(size+1)+' OFFSET %s')
def percentile(values,q):
    values=sorted(values)
    return values[max(0,__import__('math').ceil(q*len(values))-1)]
def make_manual(ctx):
    from app import jurnal_umum as domain
    expected=[]
    for role in('lajur_pilot_a','lajur_pilot_b'):
        with ctx['connect'](role)as c:
            day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
            root=uuid4()
            def values(revision,reference):
                return dict(permintaan=str(uuid4()),revisi=str(revision),tanggal=day.strftime('%d-%m-%Y'),nomor='',referensi=reference,
                    baris=[dict(akun='1110',deskripsi='Owned page oracle debit',debit='1.23',kredit='0'),
                           dict(akun='3100',deskripsi='Owned page oracle credit',debit='0',kredit='1.23')])
            domain.store(c,root,values(0,'Owned journal page oracle — ü'),'buat');c.commit()
            first=domain.source(c,root);c.commit()
            revised=values(1,'Owned journal revised oracle — ü');revised['nomor']=first['nomor']
            assert revised['nomor'],'Edit fixture must retain its canonical assigned number'
            domain.store(c,root,revised,'ubah');c.commit()
            latest=domain.source(c,root);c.commit()
            expected.append(dict(role=role,original=first['jurnal_id'],replacement=latest['jurnal_id'],
                reversal=latest['pembalik_id'],number=first['nomor'],replacement_number=latest['nomor'],day=day))
    return expected
def verify_and_measure(ctx,connect,seeded,emit,cgroup):
    from app import jurnal_umum as domain
    old,new=baseline(),domain.GENERAL_SQL
    manual=make_manual(ctx);checks=[]
    for role in('lajur_pilot_a','lajur_pilot_b'):
        other='lajur_pilot_b'if role.endswith('_a')else'lajur_pilot_a'
        foreign=set(seeded[other])
        with connect(role)as c:
            c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
            count=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
            cases=[(s,p)for s in(10,20,50,100)for p in(1,2)]
            cases +=[(20,max(1,len(seeded[role])//20)),(20,(count+19)//20),(20,10000)]
            for size,page in cases:
                offset=(page-1)*size
                before=c.execute(statement(old,size),(offset,)).fetchall()
                after=c.execute(statement(new,size),(offset,)).fetchall()
                assert before==after,'Tuple/payload parity '+role+' '+str((size,page))
                keys=[r[0]for r in after]
                oracle=[r[0]for r in c.execute('SELECT id FROM lajur.jurnal ORDER BY diposting_pada DESC,id DESC LIMIT %s OFFSET %s',(size+1,offset)).fetchall()]
                assert keys==oracle and len(keys)==len(set(keys))and not foreign.intersection(keys),'Keys/order/RLS oracle'
                checks.append(dict(role=role,size=size,page=page,rows=len(after),equal=True))
            own=next(x for x in manual if x['role']==role)
            latest=c.execute(statement(new,100),(0,)).fetchall()
            selected={row[0]:row for row in latest}
            assert all(i in selected for i in(own['original'],own['replacement'],own['reversal'])),'Manual fixture must be on first page'
            assert selected[own['reversal']][6]=='balik'and selected[own['reversal']][2]==own['number']
            assert selected[own['replacement']][2]==own['replacement_number']
            for ident in(own['original'],own['replacement'],own['reversal']):
                row=selected[ident]
                assert row[4]==own['day']and sum(x['debit']for x in row[5])==123 and sum(x['kredit']for x in row[5])==123,'Independent canonical payload/amount/date oracle'
            c.execute('ROLLBACK')
    # A committed append must not change either query's existing RR snapshot.
    role='lajur_pilot_a'
    with connect(role)as c:
        c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
        before=c.execute(statement(old,20),(0,)).fetchall()
        count_before=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
        from app import jurnal_umum as d
        with ctx['connect'](role)as writer:
            day=writer.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
            root=uuid4()
            d.store(writer,root,dict(permintaan=str(uuid4()),revisi='0',tanggal=day.strftime('%d-%m-%Y'),nomor='',referensi='Owned concurrent page append',
                baris=[dict(akun='1110',deskripsi='Owned debit',debit='0.01',kredit='0'),dict(akun='3100',deskripsi='Owned credit',debit='0',kredit='0.01')]),'buat')
            writer.commit()
        assert c.execute(statement(new,20),(0,)).fetchall()==before,'RR page changed after concurrent source append'
        assert c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]==count_before
        c.execute('ROLLBACK')
    with connect(role)as c:
        assert c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]==count_before+1,'Next snapshot must see committed append'
        c.rollback()
    emit('JOURNAL136_PARITY',dict(cases=checks,manual_payload_oracles=6,rr_append=True,next_snapshot=True,no_duplicates=True,tenant_isolation=True))
    # Paired sequential query work only; no auth profiler or concurrent caller.
    phases=[];plans=[]
    with connect(role)as c:
        c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
        for label,sql in(('baseline',old),('candidate',new)):
            for offset in(0,(max(1,len(seeded[role])//20)-1)*20):
                c.execute(statement(sql,20),(offset,)).fetchall()
        for order,label in enumerate(('baseline','candidate','candidate','baseline')):
            sql=old if label=='baseline'else new
            for case,offset in(('first',0),('deep',(max(1,len(seeded[role])//20)-1)*20)):
                before=cgroup();t=time.perf_counter();times=[]
                for _ in range(10):
                    began=time.perf_counter();c.execute(statement(sql,20),(offset,)).fetchall();times.append(1000*(time.perf_counter()-began))
                after=cgroup()
                phase=dict(order=order,label=label,case=case,times_ms=times,elapsed_ms=1000*(time.perf_counter()-t),cpu_usec=after['cpu_usec']-before['cpu_usec'],
                    throttle_usec=after['throttled_usec']-before['throttled_usec'],oom=after['oom']-before['oom'],oom_kill=after['oom_kill']-before['oom_kill'])
                phases.append(phase);emit('JOURNAL136_SQL_PHASE',phase)
                plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,TIMING OFF,FORMAT JSON)'+statement(sql,20),(offset,)).fetchone()[0]
                plans.append(dict(order=order,label=label,case=case,plan=plan));emit('JOURNAL136_PLAN',plans[-1])
        c.execute('ROLLBACK')
    summaries=[]
    for case in('first','deep'):
        for label in('baseline','candidate'):
            chosen=[x for p in phases if p['case']==case and p['label']==label for x in p['times_ms']]
            cpu=sum(p['cpu_usec']for p in phases if p['case']==case and p['label']==label)
            summaries.append(dict(case=case,label=label,n=len(chosen),p50_ms=percentile(chosen,.5),p95_ms=percentile(chosen,.95),max_ms=max(chosen),cpu_usec=cpu))
    emit('JOURNAL136_SQL_SUMMARY',dict(summaries=summaries,order='ABBA10',limits=['Shared fixture CPU, not backend-only CPU','Execution wall time includes scheduling/transport','No claim that this fixes identity timeouts']))
    return old,new
