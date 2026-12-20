"""Proposed owned-fixture DB binding validator. NOT activated in app/db.py.
Not platform authorization, not independent attestation. A reviewed factory must
verify the real hosted job and physical fixture before producing this receipt.
Production configuration/host policy remains unchanged.
"""
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,json,os,re,stat

class FixtureHeld(ValueError): pass

@dataclass(frozen=True)
class OwnedBinding:
    host:str
    nama:str
    pengguna:str
    sandi:str=field(repr=False)
    ca:str
    sslmode:str="verify-full"

def validate(values, receipt_path, *, approved_workflow_ref, candidate_sha):
    def need(ok, message):
        if not ok: raise FixtureHeld(message)
    need(not any(k.startswith(("RAILWAY_","PG")) for k in values),"External/hosted DB overrides forbidden")
    need(values.get("GITHUB_ACTIONS")=="true" and values.get("RUNNER_ENVIRONMENT")=="github-hosted","Owned hosted job required")
    need(values.get("GITHUB_REPOSITORY")=="hadimulyautama/lajur","Wrong repository")
    need(values.get("GITHUB_WORKFLOW_REF")==approved_workflow_ref,"Wrong reviewed workflow")
    need(re.fullmatch(r"[0-9a-f]{40}",candidate_sha) is not None and values.get("CANDIDATE_SHA")==candidate_sha,"Source binding mismatch")
    run=values.get("GITHUB_RUN_ID",""); attempt=values.get("GITHUB_RUN_ATTEMPT","")
    need(run.isdigit() and attempt.isdigit(),"Missing run identity")
    path=Path(receipt_path)
    need(path.is_absolute() and not path.is_symlink() and path.is_file(),"Owned receipt required")
    parent=path.parent
    need(not parent.is_symlink() and parent.is_dir(),"Unsafe fixture root")
    for target,mode in ((parent,0o700),(path,0o600)):
        s=target.stat()
        need(s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==mode,"Foreign or exposed fixture receipt")
    need(path.stat().st_size<=16384,"Unexpected receipt size")
    def unique(pairs):
        result={}
        for k,v in pairs:
            need(k not in result,"Duplicate receipt key")
            result[k]=v
        return result
    data=json.loads(path.read_text(),object_pairs_hook=unique)
    keys={"kind","run_id","attempt","candidate","fixture","host","database","identity_role","ca","ca_sha256","sslmode"}
    need(type(data)is dict and set(data)==keys,"Wrong receipt contract")
    need(data["kind"]=="owned_fullapp_fixture256_proposal","Wrong receipt kind")
    need((data["run_id"],data["attempt"],data["candidate"])==(run,attempt,candidate_sha),"Stale/foreign fixture")
    need(data["fixture"]=="lajur-app256-"+run+"-"+attempt,"Wrong owned fixture name")
    need(data["host"]=="localhost" and data["database"]=="postgres" and data["identity_role"]=="lajur_pilot_identity","Wrong loopback identity target")
    need(data["sslmode"]=="verify-full","TLS verification required")
    ca=Path(data["ca"])
    need(ca.is_absolute() and not ca.is_symlink() and ca.is_file() and ca.parent.resolve()==parent.resolve(),"CA must belong to owned fixture")
    need(ca.stat().st_size<=65536 and hashlib.sha256(ca.read_bytes()).hexdigest()==data["ca_sha256"],"CA mismatch")
    need(values.get("LAJUR_DB_HOST")==data["host"] and values.get("LAJUR_DB_NAME")==data["database"] and values.get("LAJUR_DB_USER")==data["identity_role"] and values.get("LAJUR_DB_CA")==str(ca),"Caller/receipt mismatch")
    password=values.get("LAJUR_DB_PASSWORD","")
    need(type(password)is str and 16<=len(password)<=256 and not any(c in password for c in "\x00\r\n"),"Missing synthetic role credential")
    return OwnedBinding(data["host"],data["database"],data["identity_role"],password,str(ca))
