"""Exact-source boundary only; no DB, host, login or product mutation."""
import json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PARENT="4465c118b621b91039902b960084e8f17edb652b"
PATHS={".github/workflows/purchasing236-rust.yml","backend/tests/purchase_defaults236.rs","rebuild/qa/purchasing236/check_source.py","rebuild/qa/purchasing236/README.md"}
PINS={"backend/Cargo.toml":"00df04e57daca49e10cd60952a3adf2f6fd418d3","backend/Cargo.lock":"c4ac76f1860bb9c8443960ed02f7c1de511de014","backend/src/business/models/advances.rs":"0609173df99ddb186ba73c3fbfaacd097417b8e2"}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
def main():
 e=os.environ;event=json.loads(Path(e["GITHUB_EVENT_PATH"]).read_text());pr=event["pull_request"]
 need(e.get("GITHUB_ACTIONS")=="true"and e.get("RUNNER_ENVIRONMENT")=="github-hosted","Genuine hosted runner required")
 need(e.get("GITHUB_EVENT_NAME")=="pull_request"and event["action"]in{"opened","synchronize","reopened"},"Wrong event")
 need(e.get("GITHUB_REPOSITORY")=="hadimulyautama/lajur","Wrong repo")
 need(all(r.get("full_name")=="hadimulyautama/lajur"and r.get("private")is False for r in[event["repository"],pr["head"]["repo"]]),"Public repository only")
 need(pr["base"]["ref"]=="review/purchasing236-product"and pr["base"]["sha"]==PARENT,"Wrong approved product parent")
 need(pr["head"]["ref"]=="qa/purchasing236-rust","Wrong scoped branch")
 head=pr["head"]["sha"];need(re.fullmatch("[0-9a-f]{40}",head)and head==e.get("CANDIDATE_SHA")==git("rev-parse","HEAD"),"Wrong checkout")
 need(git("rev-parse","HEAD^")==PARENT,"Wrong ancestry")
 need(set(git("diff","--name-only",PARENT,head).splitlines())==PATHS,"Only four new contract QA files")
 need(not any(k.startswith(("RAILWAY_","PG","LAJUR_"))for k in e),"No hosted or DB scope")
 need(e.get("GITHUB_RUN_ID","").isdigit()and e.get("GITHUB_RUN_ATTEMPT","").isdigit(),"Run identity missing")
 for p,sha in PINS.items():need(git("rev-parse",head+":"+p)==sha,"Candidate product or lock drift")
 print("PURCHASING236_SOURCE="+json.dumps(dict(status="VERIFIED_EXACT_RUST_READ_DTO_SOURCE",head=head,full_ci=False,beta_changed=False)),flush=True)
if __name__=="__main__":main()
