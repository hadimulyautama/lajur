"""Group immutable metadata elements once per scope; preserve canonical JSONB hashes.

The original JSONB fallback and every per-request role/schema verdict remain.
No database view, persisted result, TTL or business-data cache is introduced.
"""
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
