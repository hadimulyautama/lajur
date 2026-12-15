"""Build exact normal/recovery web images from one code-only Git snapshot.
Never publishes/deploys; no DB/auth values enter the build context.
"""
import hashlib,json,os,subprocess,tarfile,tempfile,time,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/recovery110-native'
assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
def run(args,timeout=900):
 r=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError('Scoped image build command failed: '+args[0]+' '+r.stderr[-2400:])
 return r.stdout
sha=run(['git','rev-parse','HEAD']).strip();assert sha==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']
event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['after']==sha and event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'
run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
selected=['backend/Cargo.toml','backend/Cargo.lock','backend/src','frontend/package.json','frontend/package-lock.json','frontend/index.html','frontend/tsconfig.json','frontend/vite.config.ts','frontend/src','rebuild/requirements.txt','rebuild/app','rebuild/start.py','rebuild/Dockerfile']
pins=json.loads((Path(__file__).parent/'OVERLAY-PINS.json').read_text());assert set(pins)=={'backend/src/presentation/endpoints/asset_adjustment.rs','frontend/src/asset-adjustment/main.tsx','frontend/src/asset-adjustment/Recovery.tsx'}
def hashes(root):return {f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()for f in root.rglob('*')if f.is_file()}
proof=dict(status='BUILT_EXACT_NORMAL_RECOVERY_IMAGES_NOT_DEPLOYED',normal_source_sha=sha,overlay_sha256=pins,images={},schema_changed=False,beta_changed=False)
with tempfile.TemporaryDirectory(prefix='recovery76-compiler-inputs-')as tmp:
 root=Path(tmp);archive=root/'source.tar'
 with archive.open('wb')as out:subprocess.run(['git','archive','HEAD',*selected],cwd=ROOT,stdout=out,check=True,timeout=30)
 normal=root/'normal';normal.mkdir()
 with tarfile.open(archive)as tar:tar.extractall(normal,filter='data')
 recovery=root/'recovery';shutil.copytree(normal,recovery)
 for name,pin in pins.items():
  raw=(Path(__file__).parent/'overlay'/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==pin
  dest=recovery/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
 a,b=hashes(normal),hashes(recovery);assert {n for n in set(a)|set(b)if a.get(n)!=b.get(n)}==set(pins)
 proof['same_compiler_inputs_except_three_reviewed_overlay_files']=True;proof['normal_compiler_input_files']=len(a)
 proof['normal_input_manifest_sha256']=hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 for key,folder in [('normal',normal),('recovery',recovery)]:
  image='lajur-recovery76-'+key+':'+run_id+'-'+attempt;start=time.monotonic()
  run(['docker','build','--platform','linux/amd64','-f',str(folder/'rebuild/Dockerfile'),'-t',image,str(folder)],timeout=1200)
  ident=run(['docker','image','inspect','--format','{{.Id}}',image]).strip()
  proof['images'][key]=dict(tag=image,image_id=ident,build_seconds=round(time.monotonic()-start,3))
  print('NEXT110_RECOVERY_IMAGE_BUILD='+json.dumps(dict(profile=key,**proof['images'][key])),flush=True)
Path(os.environ['RECOVERY_BUILD_PROOF']).write_text(json.dumps(proof,indent=2)+'\n')
print('OWNED_RECOVERY_BUILD_CONTEXTS_REMOVED',flush=True)
