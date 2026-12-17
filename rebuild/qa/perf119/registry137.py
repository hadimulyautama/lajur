"""Exact PERF137 query pair only. No auth/lease/config/guard relaxation."""
import hashlib,json
from pathlib import Path
from app import next110_startup as registry
OLD='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
NEW='a04c6e0a0f9615561d63bf5a17e81b0d792933717e87a334c45191d5baa1246b'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def preflight():
 root=Path('/qa108/src')
 original=root/'rebuild/tools/next110_registry76_installer.sql'
 assert sha(original)==OLD and sha(root/'rebuild/app/next110_registry.sql')==NEW
 assert registry.pinned()and registry.REGISTRY_SQL_SHA==NEW
 # Positive/drift/overload/immutable installer proofs already passed natively.
 # Do not rerun those checks or unrelated journal/Book/paging suites.
 return dict(runtime_base='de47b740961d0a3d24329bf6a5f2ce073f7ec408',product='f72a411118b5f0c90419c703e1792f59338d4b68',native_component_run=49950780867,old=OLD,new=NEW,scope='Exact reviewed runtime registry query and matching pin only; no scalar cache')
class Variants:
 def __init__(self):
  self.new_path=registry.SQL_PATH
  self.old_path=Path('/qa108/src/rebuild/tools/next110_registry76_installer.sql')
  self.old=self.old_path.read_text();self.new=self.new_path.read_text()
  assert hashlib.sha256(self.old.encode()).hexdigest()==OLD and hashlib.sha256(self.new.encode()).hexdigest()==NEW
 def apply(self,label):
  assert label in('baseline','candidate')
  # In this owned QA process only, point both the byte pin and the executed
  # query at the exact original127 or exact reviewed candidate. Each variant
  # must pass its genuine unchanged pinned() function; never fake ready().
  registry.SQL_PATH=self.old_path if label=='baseline'else self.new_path
  registry.REGISTRY_SQL=self.old if label=='baseline'else self.new
  registry.REGISTRY_SQL_SHA=OLD if label=='baseline'else NEW
  assert registry.pinned()
