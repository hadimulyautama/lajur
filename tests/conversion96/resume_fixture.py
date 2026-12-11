"""Reconcile the failed startup before using the existing dependency repair."""
from pathlib import Path
W=Path(__file__).resolve().parents[2]
for name in ['repair_runtime_dependencies.py','resume_runtime.py']:
 p=W/'tests/direct_return74'/name;s=p.read_text()
 for old,new in [('FIXTURE74-SOURCE73-system1.json','FIXTURE74-SOURCE73-conversion96.json'),('HTTP74-RUNTIME-START.json','HTTP96-RUNTIME-START.json'),('HTTP74-DEPENDENCY-REPAIR.json','HTTP96-DEPENDENCY-REPAIR.json'),('HTTP74-RUNTIME-RESUME2.json','HTTP96-RUNTIME-RESUME2.json')]:s=s.replace(old,new)
 if name=='resume_runtime.py':
  needle="r.update(status='INTENT_RESUME_SAME_RUNTIME_AFTER_DEPENDENCY_REPAIR'"
  addition="child=child.replace(\"env.update(flags);\",\"env.update(flags);env['LAJUR_SYSTEM_PASSWORDS_JSON']=json.dumps({k:v for k,v in auth['db_passwords'].items()if k.startswith('lajur_sistem_')});\")\n"
  assert s.count(needle)==1;s=s.replace(needle,addition+needle)
 exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})
