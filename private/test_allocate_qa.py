"""Offline allocation guards; no PostgreSQL or role creation."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import allocate_qa as a

def registry():
    return SimpleNamespace(target_id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',generation=1,
      target=SimpleNamespace(host='fixture-beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256='a'*64),
      identity_role='lajur_identity_web',bindings=(
        SimpleNamespace(actor='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',company='dddddddd-dddd-4ddd-8ddd-dddddddddddd',role='lajur_qa_actor_a'),
        SimpleNamespace(actor='cccccccc-cccc-4ccc-8ccc-cccccccccccc',company='eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',role='lajur_qa_actor_b')))
class Cursor:
    def __init__(self,rows):self.rows=rows
    def fetchall(self):return self.rows
class Admin:
    def __init__(self,rows):self.rows=rows;self.calls=[]
    def execute(self,sql,params=None):self.calls.append((sql,params));return Cursor(self.rows)
class Tests(unittest.TestCase):
    def setUp(self):
        self.host=patch('private_preflight.HOST','fixture-beta.railway.internal')
        self.host.start()
        self.addCleanup(self.host.stop)
        self.ca=patch('private_preflight.CA_SHA256','a'*64)
        self.ca.start()
        self.addCleanup(self.ca.stop)
    def test_role_set_is_distinct_and_only_expected_login_roles(self):
        specs=a._specs(registry());self.assertEqual(len(specs),8)
        self.assertEqual([n for n,login in specs if login],['lajur_qa_migrator','lajur_identity_web','lajur_qa_actor_a','lajur_qa_actor_b'])
        r=registry();r.bindings[0].role='lajur_draft_auditor'
        with self.assertRaises(ValueError):a._specs(r)
        r=registry();r.bindings[0].role='postgres'
        with self.assertRaises(ValueError):a._specs(r)
    def test_existing_roles_must_match_owned_markers_and_no_privilege(self):
        r=registry();specs=a._specs(r)
        rows=[(name,login,False,False,False,False,False,False,False,a._role_marker(r,name)) for name,login in specs]
        self.assertTrue(a._role_state(Admin(rows),r,specs))
        self.assertFalse(a._role_state(Admin([]),r,specs))
        for bad in (rows[:-1],rows[:-1]+[rows[-1][:-1]+('wrong',)],rows[:-1]+[(rows[-1][0],False,False,True,*rows[-1][4:])]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):a._role_state(Admin(bad),r,specs)
    def test_other_database_public_connect_must_already_be_denied(self):
        class Db:
            def __init__(self,value):self.value=value;self.calls=[]
            def execute(self,sql,params):self.calls.append(sql);return SimpleNamespace(fetchone=lambda:(self.value,))
        broad=Db(1)
        with self.assertRaises(ValueError):a._external_connect_denied(broad,a._specs(registry()),roles_exist=False)
        self.assertTrue(all(sql.lstrip().upper().startswith('SELECT') for sql in broad.calls))
        locked=Db(0);a._external_connect_denied(locked,a._specs(registry()),roles_exist=True)
        self.assertEqual(len(locked.calls),2)
    def test_failed_preapproval_does_not_connect(self):
        import manual_pilot_trusted_source as trusted
        import phase_evidence
        import psycopg
        r=registry()
        with patch.object(trusted,'load_server_registry',return_value=r),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(phase_evidence,'verify_preinstall',side_effect=ValueError),patch.object(psycopg,'connect') as connect:
            with self.assertRaises(ValueError):a.allocate()
            connect.assert_not_called()
if __name__=='__main__':unittest.main()
