"""Candidate-only set aggregation experiment; original hashes/guard are the oracle."""
def grouped(query):
    anchor='\n metadata AS(SELECT s.key,CASE WHEN'
    assert query.count(anchor)==1
    prefix,rest=query.split(anchor,1)
    assert prefix.endswith(',')
    prefix=prefix[:-1]
    left,right=rest.split('ELSE jsonb_build_object(',1)
    # Retain the byte-exact JSONB fallback for unsupported text layouts.
    assert right.endswith("FROM metadata ORDER BY key")
    groups=[]
    for table,order,scope in (
        ('columns','x.name,x.attnum','relations'),('indexes','x.name,x.definition','relations'),
        ('policies','x.name,x.polname','relations'),('functions','x.name,x.signature','functions'),
        ('relations','x.name','relations'),('constraints','x.name,x.conname','relations')):
        groups.append(table+"_aggregate AS MATERIALIZED(SELECT m.key,'['||string_agg(x.txt,', ' ORDER BY "+order+")||']'AS txt FROM "+table+"_text x JOIN scope_"+scope+" m ON m.member_name=x.name GROUP BY m.key)")
    groups.append("""trigger_members AS MATERIALIZED(
 SELECT m.key,t.ordinal FROM triggers_text t JOIN rels r ON r.oid=t.relid JOIN scope_relations m ON m.member_name=r.relname
 UNION SELECT m.key,t.ordinal FROM triggers_text t JOIN fk_members f ON f.oid=t.tgconstraint JOIN scope_relations m ON m.member_name=f.name)""")
    groups.append("triggers_aggregate AS MATERIALIZED(SELECT m.key,'['||string_agg(t.txt,', ' ORDER BY t.ordinal)||']'AS txt FROM trigger_members m JOIN triggers_text t ON t.ordinal=m.ordinal GROUP BY m.key)")
    fields=('columns','indexes','policies','triggers','functions','relations','constraints')
    args=[]
    for i,name in enumerate(fields):
        args.append("'"+('{'if i==0 else', ')+'"'+name+'": '+"'")
        args.append("coalesce((SELECT txt FROM "+name+"_aggregate WHERE key=s.key),'null')")
    args.append("'}'")
    return prefix+',\n '+',\n '.join(groups)+",\n metadata AS(SELECT s.key,CASE WHEN(SELECT matches FROM format_layout)THEN concat("+','.join(args)+")ELSE jsonb_build_object("+right

def probe(ctx):
    import json,time
    from app import catalogue_reads118 as old,catalogue_projection111 as scopes
    from app.read_snapshot95 import _checks
    from app.health_catalogue import _key
    spec=scopes.spec(tuple(sorted(_key(q,p)for q,p,e in _checks())))
    assert spec is not None
    selected,params=spec;candidate=grouped(old.QUERY);observations=[]
    for role in('lajur_pilot_a','lajur_pilot_b'):
        with ctx['connect'](role)as c:
            c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
            expected=c.execute(old.QUERY,params).fetchall()
            actual=c.execute(candidate,params).fetchall()
            assert len(expected)==len(selected)and expected==actual
            for label,query in(('baseline',old.QUERY),('prototype',candidate)):
                plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,SETTINGS,FORMAT JSON)'+query,params).fetchone()[0][0]
                nodes=[]
                def walk(node):
                    nodes.append(dict(node=node['Node Type'],actual_ms=node.get('Actual Total Time'),rows=node.get('Actual Rows'),loops=node.get('Actual Loops'),shared_hits=node.get('Shared Hit Blocks',0),shared_reads=node.get('Shared Read Blocks',0)))
                    for child in node.get('Plans',[]):walk(child)
                walk(plan['Plan'])
                observations.append(dict(role=role,label=label,execution_ms=plan['Execution Time'],planning_ms=plan['Planning Time'],hashes=len(actual),jit=plan.get('JIT'),nodes=sorted(nodes,key=lambda x:(x['actual_ms']or 0)*(x['loops']or 1),reverse=True)[:12]))
            c.execute('ROLLBACK')
    return dict(status='PROTOTYPE_NATIVE_PARITY_NOT_RELEASED',observations=observations,no_schema_change=True,no_cached_verdict=True)
