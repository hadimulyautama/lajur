"""Offline catalogue-oracle contract only; not proof of PostgreSQL ACLs."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_staff_readiness  # Sets up isolated Django models without a DB.
from hosted_profile.trial_balance_reader import _reader_guard, _verify_function_definitions as verify_real

TABLES=('accounts','journal_entries','journal_lines')
class Cursor:
    def __init__(self,value):self.value=value
    def fetchone(self):return self.value
    def fetchall(self):return self.value
class Fake:
    def __init__(self,rows):self.rows=iter(rows)
    def execute(self,*args):return Cursor(next(self.rows))

def valid():
    identity=('reader','reader',True,False,False,False,False,False,False,False,'actor','company')
    tables=[(name,True,True,False,True,False,False) for name in TABLES]
    policies=[(name,'r',True,'(company_id = lajur_private.current_company())',True) for name in TABLES]
    functions=[('lajur_private','current_company',0),('lajur_private','current_actor',0),('lajur_identity','lock_draft_authority',0)]
    return [identity,tables,policies,(0,),(0,),functions]

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.pin_patch=patch('hosted_profile.trial_balance_reader._verify_function_definitions')
        self.pin_patch.start();self.addCleanup(self.pin_patch.stop)
    def test_no_pins_is_default_denied(self):
        with self.assertRaises(ValueError): verify_real(Fake([]))
    def test_function_pin_checks_body_and_nonlogin_owner(self):
        import hashlib
        names=[('lajur_private','current_actor'),('lajur_private','current_company'),('lajur_identity','lock_draft_authority')]
        definition='synthetic definition'
        digest=hashlib.sha256(definition.encode()).hexdigest()
        pins={schema+'.'+name:{'sha256':digest,'owner':'fixture_owner','security_definer':True} for schema,name in names}
        rows=[(schema,name,definition,'fixture_owner',False,False,False,False,False,False,True,['search_path=pg_catalog'],False) for schema,name in names]
        with patch('hosted_profile.report_trust_anchor.EXPECTED_FUNCTIONS',pins):
            verify_real(Fake([rows]))
            changed=list(rows);changed[0]=(*changed[0][:2],'tampered',*changed[0][3:])
            with self.assertRaises(ValueError):verify_real(Fake([changed]))
            changed=list(rows);changed[0]=(*changed[0][:4],True,*changed[0][5:])
            with self.assertRaises(ValueError):verify_real(Fake([changed]))

    def test_accepts_exact_fixture_shape(self):
        _reader_guard(Fake(valid()),'actor','company','reader')
    def test_signed_registry_rejects_separate_reader_for_same_pair(self):
        import time
        from uuid import uuid4
        from verified_standalone import ServerRegistry,Binding,_validate
        from standalone_target_registry import DedicatedTarget
        actor,company=str(uuid4()),str(uuid4())
        target=DedicatedTarget('identity.railway.internal',5432,'synthetic',Path('/synthetic/ca'), 'a'*64)
        registry=ServerRegistry(target,str(uuid4()),1,'identity_web',
            (Binding(actor,company,'draft_writer',lambda:'x'),Binding(actor,company,'report_reader',lambda:'y')),
            Path('/synthetic'), 'synthetic.example.test',int(time.time())+60,'b'*64)
        with self.assertRaises(ValueError): _validate(registry)

    def test_denies_wrong_tenant_and_write_access(self):
        rows=valid();rows[0]=rows[0][:-1]+('other',)
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
        rows=valid();rows[3]=(1,)
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
    def test_canonical_pid_binder_policy_is_not_a_reader_policy(self):
        rows=valid()
        rows[2][0]=(rows[2][0][0],'r',True,'company_id=ledger.current_company()',True)
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
        rows=valid()
        rows[2][0]=(rows[2][0][0],'*',True,'company_id=lajur_private.current_company()',True)
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')

    def test_denies_missing_policy_public_and_executable_writer(self):
        rows=valid();rows[2]=rows[2][:-1]
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
        rows=valid();rows[2][0]=(*rows[2][0][:-1],False)
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
        rows=valid();rows[5].append(('ledger','write_anything',0))
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')
        rows=valid();rows[5].append(('ledger','current_company',1))
        with self.assertRaises(ValueError):_reader_guard(Fake(rows),'actor','company','reader')

if __name__=='__main__':unittest.main()
