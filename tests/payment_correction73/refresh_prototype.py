"""Replace scoped prototype functions only; one disposable database, no release."""
import hashlib,json,re,subprocess,sys
from client import Client,ROOT,DOCKER,literal
sys.path.insert(0,str(ROOT/'rebuild/tools'));from aset64_source import definition
c=Client();m=c.manifest;files=['0073_payment_correction_core.sql','0073_payment_correction_write.sql']
raw='\n'.join((ROOT/'backend/migrations'/n).read_text()for n in files);names=re.findall(r'^CREATE FUNCTION lajur\.(\w+)\(',raw,re.M)
assert len(names)==len(set(names));definitions='\n'.join(definition(raw,n)for n in names)
bridge="""DO $delta73$DECLARE src text;decl text;attrs jsonb;after_attrs jsonb;anchor text;BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,decl,attrs FROM pg_proc p WHERE p.oid='lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)'::regprocedure;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'1d2ad371557385a337269ea989677ae1e2e9bec8d4133e87b328399ff567f0a0'THEN RAISE EXCEPTION 'Exact prototype27 input required';END IF;
 anchor:=E' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();\\n';
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Exact prototype27 anchor required';END IF;
 EXECUTE replace(decl,src,replace(src,anchor,anchor||E' PERFORM lajur._validasi_kaki_koreksi73(t,p_id,p_tagihan,p_key,p_hari,p_kas,p_jumlah,p_ref,p_asal);\\n'));
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE p.oid='lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)'::regprocedure;
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Prototype27 attributes changed';END IF;
END $delta73$;"""
# Catalog-derived signatures are only used for REVOKE on our exact whitelist.
revoke="DO $acl$DECLARE f regprocedure;BEGIN FOR f IN SELECT p.oid::regprocedure FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN("+','.join(literal(n)for n in names)+")LOOP EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',f);END LOOP;END $acl$;"
source='SET LOCAL ROLE lajur_pilot_owner;\n'+definitions+'\n'+bridge+'\n'+revoke+'\nGRANT EXECUTE ON FUNCTION lajur.pratinjau_koreksi_pembayaran73(jsonb),lajur.simpan_koreksi_pembayaran73(jsonb)TO lajur_pilot_a,lajur_pilot_b;'
sha=hashlib.sha256(source.encode()).hexdigest();out=ROOT/'docs/qa/payment_correction73'/('PROTOTYPE-DELTA-'+sha[:12]+'.json');assert not out.exists()
r=dict(status='INTENT_SCOPED_PROTOTYPE_DELTA',database=m['database'],source_sha256=sha,functions=names,before=c.image(),beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();q=subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',m['database']],input='BEGIN;\n'+source+'\nCOMMIT;\n',capture_output=True,text=True,timeout=30)
r.update(exit=q.returncode,stderr=q.stderr,after=c.image());save();assert q.returncode==0,q.stderr;assert r['after']==r['before']
acl=c.sql("SELECT jsonb_build_object('private_guard',has_function_privilege('lajur._validasi_kaki_koreksi73(uuid,uuid,uuid,uuid,date,text,bigint,text,uuid)','EXECUTE'),'private_plan',has_function_privilege('lajur._rencana_koreksi73(uuid,uuid,jsonb,uuid)','EXECUTE'),'audit_write',has_table_privilege('lajur.koreksi_pembayaran73','INSERT'));")
assert acl==dict(private_guard=False,private_plan=False,audit_write=False)
r.update(status='PASS_SCOPED_PROTOTYPE_DELTA_FINANCIAL_STATE_IDENTICAL',acl=acl);save();print(json.dumps(dict(status=r['status'],database=m['database'],source_sha256=sha)))
