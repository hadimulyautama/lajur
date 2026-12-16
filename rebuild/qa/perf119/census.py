"""Source census for every registered page and descendant route on exact118.

No application request, database connection, worker, production data or secret.
Static hints are not executed-query counts and never establish runtime coverage.
"""
import ast
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

BASE='1be3841dfd593ca3749d64b344afa81ea44a1a2e'
ROOT=Path(__file__).resolve().parents[3]
APP=ROOT/'rebuild/app'
def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()
def name(node):
    if isinstance(node,ast.Name):return node.id
    if isinstance(node,ast.Attribute):return name(node.value)+'.'+node.attr
    return ''
def literal(node):
    try:return ast.literal_eval(node)
    except (ValueError,TypeError,SyntaxError):return None

def main():
    assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
    assert os.getenv('GITHUB_EVENT_NAME')=='push' and os.getenv('GITHUB_REF')=='refs/heads/diag/perf119-pages'
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    assert event['repository']['private']
    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    assert head==os.environ['GITHUB_SHA']
    assert subprocess.check_output(['git','merge-base',BASE,head],text=True).strip()==BASE
    assert not any(k.startswith(('RAILWAY_','LAJUR_DB_','PGPASSWORD'))for k in os.environ)
    sources={};functions={};aliases={};constants={};parents={}
    for path in sorted(APP.glob('*.py')):
        module='app.'+path.stem
        text=path.read_text()
        tree=ast.parse(text,filename=str(path))
        sources[module]={'path':path.relative_to(ROOT).as_posix(),'sha256':sha(text),'text':text,'tree':tree}
        aliases[module]={};constants[module]={}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):parents[child]=node
            if isinstance(node,ast.ImportFrom):
                prefix=('app.'+(node.module or '')).rstrip('.')if node.level else (node.module or '')
                for alias in node.names:
                    aliases[module][alias.asname or alias.name]=prefix+'.'+alias.name
            elif isinstance(node,ast.Import):
                for alias in node.names:aliases[module][alias.asname or alias.name]=alias.name
            elif isinstance(node,(ast.Assign,ast.AnnAssign)) and parents.get(node)is tree:
                value=literal(node.value)
                targets=node.targets if isinstance(node,ast.Assign)else[node.target]
                if isinstance(value,str):
                    for target in targets:
                        if isinstance(target,ast.Name):constants[module][target.id]=value
        def collect(body,prefix=''):
            for node in body:
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    key=module+'.'+prefix+node.name
                    functions[key]=(module,node)
                    collect(node.body,prefix+node.name+'.')
                elif isinstance(node,ast.ClassDef):collect(node.body,prefix+node.name+'.')
        collect(tree.body)
    def target(module,fn,node):
        raw=name(node)
        if not raw:return ''
        first,*rest=raw.split('.')
        if first in aliases[module]:
            return '.'.join([aliases[module][first]]+rest)
        if '.'not in raw:
            current=fn.rsplit('.',1)[0]+'.'+raw
            if current in functions:return current
            return module+'.'+raw
        return module+'.'+raw
    edges={};details={};queries={}
    for key,(module,fn)in functions.items():
        calls=[];sql_refs=[];snapshots=[];loop_calls=[];writes=[]
        for node in ast.walk(fn):
            if not isinstance(node,ast.Call):continue
            raw=name(node.func)
            callee=target(module,key,node.func)
            if callee in functions:calls.append(callee)
            in_loop=False;child=node;p=parents.get(node)
            while p is not None and p is not fn:
                if isinstance(p,(ast.For,ast.AsyncFor))and child is not p.iter:in_loop=True
                elif isinstance(p,ast.While):in_loop=True
                elif isinstance(p,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp))and child not in [g.iter for g in p.generators]:in_loop=True
                child=p;p=parents.get(p)
            if in_loop and callee in functions:loop_calls.append(callee)
            if raw.rsplit('.',1)[-1]in('_principal','principal'):
                opts={kw.arg:literal(kw.value)for kw in node.keywords}
                snapshots.append({'line':node.lineno,'read_snapshot':opts.get('read_snapshot')is True,'preview_snapshot':opts.get('preview_snapshot')is True})
            if raw.endswith('.execute')or raw.endswith('.executemany'):
                expr=node.args[0]if node.args else None
                text=literal(expr)
                if isinstance(expr,ast.Name):text=constants[module].get(expr.id)
                elif isinstance(expr,ast.Attribute):
                    resolved=target(module,key,expr)
                    m,_,c=resolved.rpartition('.')
                    text=constants.get(m,{}).get(c)
                record={'path':sources[module]['path'],'line':node.lineno,'function':key,'in_loop':in_loop,'dynamic':not isinstance(text,str)}
                if isinstance(text,str):
                    record.update(sha256=sha(text),prefix=text.strip()[:160],has_limit=bool(re.search(r'\bLIMIT\b',text,re.I)),has_offset=bool(re.search(r'\bOFFSET\b',text,re.I)),aggregate=bool(re.search(r'\b(SUM|GROUP BY|DISTINCT|COUNT)\b',text,re.I)),lajur=bool(re.search(r'\blajur\.',text)),mutation=bool(re.search(r'^\s*(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|CREATE)\b',text,re.I)))
                    if record['mutation']:writes.append(record['line'])
                qkey=sources[module]['path']+':'+str(node.lineno)
                queries[qkey]=record;sql_refs.append(qkey)
            if re.search(r'\.(simpan|posting|store|save|delete|hapus|apply|execute7[0-9])',raw):writes.append(node.lineno)
        edges[key]=set(calls)
        details[key]={'sql':sorted(set(sql_refs)),'principal':snapshots,'loop_calls':sorted(set(loop_calls)),'possible_write_lines':sorted(set(writes)),'ready_calls':sum(1 for n in ast.walk(fn)if isinstance(n,ast.Call)and name(n.func).endswith(('.ready','.installed','.present','.contract')))}
    def reachable(root):
        result=set();queue=[root]
        while queue:
            item=queue.pop()
            if item in result or item not in functions:continue
            result.add(item);queue.extend(edges[item]-result)
        return result
    routes=[];runtime_import={'status':'NOT_RUN'}
    # Import registers routes only. Fail closed if any module attempts DB access.
    flags=set(re.findall(r"""['"](LAJUR_[A-Z0-9_]+)['"]""",'\n'.join(s['text']for s in sources.values())))
    values={key:('0'if any(x in key for x in ('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1')for key in flags if key.endswith(('_ENABLED','_POSTING'))}
    sys.path.insert(0,str(ROOT/'rebuild'))
    try:
        import psycopg
        with patch.dict(os.environ,values),patch.object(psycopg,'connect',side_effect=AssertionError('No DB during source census')):
            app=importlib.import_module('app.main').app
            from fastapi.routing import APIRoute
            for position,route in enumerate(app.routes):
                if not isinstance(route,APIRoute):continue
                endpoint=route.endpoint
                root=endpoint.__module__+'.'+endpoint.__qualname__.replace('.<locals>.','.')
                nodes=reachable(root)
                refs=sorted({ref for n in nodes for ref in details[n]['sql']})
                binds=[p for n in nodes for p in details[n]['principal']]
                method=sorted(route.methods or ())
                kind='api'if route.path.startswith('/api/')else'asset'if route.path.startswith('/static/')else'page'
                routes.append({'order':position,'path':route.path,'methods':method,'kind':kind,'depth':len([p for p in route.path.split('/')if p]),'handler':root,'file':sources.get(endpoint.__module__,{}).get('path'), 'line':inspect.getsourcelines(endpoint)[1],'reachable_functions':len(nodes),'sql_source_sites':len(refs),'sql_refs':refs,'principal_bindings':binds,'ready_source_calls':sum(details[n]['ready_calls']for n in nodes),'possible_write_functions':sorted(n for n in nodes if details[n]['possible_write_lines']),'loop_query_hints':sorted(n for n in nodes if any(queries[q]['in_loop']for q in details[n]['sql'])),'coverage':'SOURCE_AUDITED; RUNTIME_NOT_TESTED'})
            runtime_import={'status':'REGISTERED_WITHOUT_DB_OR_STARTUP','routes':len(routes),'feature_flags_count':len(values)}
    except Exception as error:
        runtime_import={'status':'BLOCKED','error_type':type(error).__name__,'message':str(error)[:180]}
    source_routes=[]
    for module,s in sources.items():
        for node in ast.walk(s['tree']):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                for decorator in node.decorator_list:
                    if isinstance(decorator,ast.Call)and isinstance(decorator.func,ast.Attribute)and decorator.func.attr.lower()in('get','post','put','patch','delete','api_route'):
                        path=literal(decorator.args[0])if decorator.args else None
                        if isinstance(path,str):source_routes.append({'path':path,'method':decorator.func.attr.upper(),'file':s['path'],'handler':node.name,'line':node.lineno})
    frontend=[p.relative_to(ROOT).as_posix()for p in (ROOT/'frontend/src').rglob('*')if p.is_file()and p.suffix in('.ts','.tsx')]
    backend=[p.relative_to(ROOT).as_posix()for p in (ROOT/'backend/src').rglob('*.rs')]
    result={'status':'SOURCE_CENSUS_ONLY','base':BASE,'candidate':head,'runtime_registration':runtime_import,'counts':{'python_modules':len(sources),'functions':len(functions),'registered_routes':len(routes),'get_page_routes':sum('GET'in r['methods']and r['kind']=='page'for r in routes),'source_decorated_routes':len(source_routes),'sql_source_sites':len(queries),'frontend_sources':len(frontend),'rust_sources':len(backend)},'routes':routes,'source_routes':source_routes,'queries':list(queries.values()),'source_hashes':{s['path']:s['sha256']for s in sources.values()},'frontend_sources':frontend,'rust_sources':backend,'limits':['Static call graph and source hints are not executed-query counts or runtime page coverage','Registered parameterized routes require valid synthetic source documents before deep HTTP tests','No browser, database, worker, full CI or Beta request executed']}
    output=Path(os.environ['RUNNER_TEMP'])/'lajur-perf119-census'
    output.mkdir(mode=0o700)
    (output/'inventory.json').write_text(json.dumps(result,indent=2))
    lines=['# All-page performance census119','','Base: '+BASE,'','Source audit only; runtime coverage remains explicit.','','| Method | Route | Handler | SQL sites (static) | Principal bindings | Runtime |','|---|---|---|---:|---:|---|']
    for row in routes:lines.append('|'+','.join(row['methods'])+'|'+row['path']+'|'+row['handler']+'|'+str(row['sql_source_sites'])+'|'+str(len(row['principal_bindings']))+'|NOT_TESTED|')
    (output/'MATRIX.md').write_text('\n'.join(lines)+'\n')
    print('PERF119_SUMMARY='+json.dumps({k:result[k]for k in('status','base','candidate','runtime_registration','counts','limits')},sort_keys=True),flush=True)
    compact=[]
    for row in routes:
        item={k:row[k]for k in('order','path','methods','kind','depth','handler','file','line','sql_source_sites','ready_source_calls')}
        item.update(read_snapshot_bindings=sum(x['read_snapshot']for x in row['principal_bindings']),default_principal_bindings=sum(not x['read_snapshot']and not x['preview_snapshot']for x in row['principal_bindings']),possible_write_functions=len(row['possible_write_functions']),loop_query_hints=row['loop_query_hints'][:5])
        compact.append(item)
    for i in range(0,len(compact),20):print('PERF119_ROUTES='+json.dumps(compact[i:i+20],sort_keys=True),flush=True)
    for i in range(0,len(queries),40):print('PERF119_SQL='+json.dumps(list(queries.values())[i:i+40],sort_keys=True),flush=True)
if __name__=='__main__':main()
