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

def _owned_directory(path):
    """Open each directory from / without following symlinks or unsafe owners."""
    if not path.is_absolute() or ".." in path.parts:
        raise FixtureHeld("Absolute unaliased fixture directory required")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    fd=None
    try:
        fd=os.open("/",flags)
        for part in ("",)+path.parts[1:]:
            if part:
                child=os.open(part,flags,dir_fd=fd)
                os.close(fd);fd=child
            info=os.fstat(fd);mode=stat.S_IMODE(info.st_mode)
            if info.st_uid not in (0,os.getuid()):
                raise FixtureHeld("Foreign fixture directory ancestor")
            if mode&0o022 and not mode&stat.S_ISVTX:
                raise FixtureHeld("Mutable fixture directory ancestor")
        info=os.fstat(fd)
        if info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
            raise FixtureHeld("Private owned fixture directory required")
        result=fd;fd=None
        return result
    except OSError:
        raise FixtureHeld("Unsafe or unavailable fixture directory") from None
    finally:
        if fd is not None:os.close(fd)

def _owned_bytes(directory,name,limit,*,receipt=False):
    """Use the trusted directory FD for bounded receipt and CA reads."""
    fd=None
    try:
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=directory)
        info=os.fstat(fd);mode=stat.S_IMODE(info.st_mode)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid():
            raise FixtureHeld("Owned regular fixture file required")
        if (receipt and mode!=0o600) or (not receipt and mode&0o022):
            raise FixtureHeld("Exposed or mutable fixture file")
        if info.st_size>limit:raise FixtureHeld("Unexpected fixture file size")
        with os.fdopen(fd,"rb")as stream:
            fd=None;raw=stream.read(limit+1)
        if len(raw)>limit:raise FixtureHeld("Unexpected fixture file size")
        return raw
    except OSError:
        raise FixtureHeld("Unsafe or unavailable fixture file") from None
    finally:
        if fd is not None:os.close(fd)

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
    need(path.is_absolute() and ".." not in path.parts,"Absolute unaliased receipt required")
    parent=path.parent
    def unique(pairs):
        result={}
        for k,v in pairs:
            need(k not in result,"Duplicate receipt key")
            result[k]=v
        return result
    directory=_owned_directory(parent)
    try:
        data=json.loads(_owned_bytes(directory,path.name,16384,receipt=True),object_pairs_hook=unique)
        keys={"kind","run_id","attempt","candidate","fixture","host","database","identity_role","ca","ca_sha256","sslmode"}
        need(type(data)is dict and set(data)==keys,"Wrong receipt contract")
        need(data["kind"]=="owned_fullapp_fixture256_proposal","Wrong receipt kind")
        need((data["run_id"],data["attempt"],data["candidate"])==(run,attempt,candidate_sha),"Stale/foreign fixture")
        need(data["fixture"]=="lajur-app256-"+run+"-"+attempt,"Wrong owned fixture name")
        need(data["host"]=="localhost" and data["database"]=="postgres" and data["identity_role"]=="lajur_pilot_identity","Wrong loopback identity target")
        need(data["sslmode"]=="verify-full","TLS verification required")
        ca=Path(data["ca"])
        need(ca.is_absolute() and ".." not in ca.parts and ca.parent==parent,"CA must belong to owned fixture")
        need(hashlib.sha256(_owned_bytes(directory,ca.name,65536)).hexdigest()==data["ca_sha256"],"CA mismatch")
        need(values.get("LAJUR_DB_HOST")==data["host"] and values.get("LAJUR_DB_NAME")==data["database"] and values.get("LAJUR_DB_USER")==data["identity_role"] and values.get("LAJUR_DB_CA")==str(ca),"Caller/receipt mismatch")
    finally:
        os.close(directory)
    password=values.get("LAJUR_DB_PASSWORD","")
    need(type(password)is str and 16<=len(password)<=256 and not any(c in password for c in "\x00\r\n"),"Missing synthetic role credential")
    return OwnedBinding(data["host"],data["database"],data["identity_role"],password,str(ca))
