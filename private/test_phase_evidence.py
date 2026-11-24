"""Real ephemeral signer tests; no production keys, sockets or database."""
import base64,hashlib,json,os,subprocess,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
import phase_evidence as p

NOW=2000000000
TARGET='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
RESTORE='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
REGISTRY=SimpleNamespace(target_id=TARGET,generation=1,target=SimpleNamespace(database=p.DATABASE),config_sha256='d'*64)

def raw(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def digest(value):return hashlib.sha256(value).hexdigest()

class Tests(unittest.TestCase):
    def setUp(self):
        fixture={'PROJECT':'00000000-0000-4000-8000-000000000001','ENVIRONMENT':'00000000-0000-4000-8000-000000000002','SERVICE':'00000000-0000-4000-8000-000000000003','VOLUME':'fixture-volume','VOLUME_ID':'00000000-0000-4000-8000-000000000004'}
        self.pins=patch.multiple(p,**fixture);self.pins.start();self.addCleanup(self.pins.stop)

    def test_unpinned_target_denied_even_for_signed_evidence(self):
        bundle=self.bundle('preinstall')
        with patch.object(p,'PROJECT',None),self.assertRaises(ValueError):self.verify(bundle,'preinstall')

    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='lajur-phase-test-');cls.root=Path(cls.tmp.name)
        cls.binary='/usr/bin/openssl';cls.binpin=digest(Path(cls.binary).read_bytes())
        for name in ('one','two'):
            subprocess.run([cls.binary,'genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048','-out',str(cls.root/(name+'.key'))],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            subprocess.run([cls.binary,'pkey','-in',str(cls.root/(name+'.key')),'-pubout','-out',str(cls.root/(name+'.pem'))],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.pub=(cls.root/'one.pem').read_bytes();cls.pin=digest(cls.pub)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def sign(self,data,key='one'):
        src=self.root/'payload';dst=self.root/'signature';src.write_bytes(data)
        subprocess.run([self.binary,'dgst','-sha256','-sign',str(self.root/(key+'.key')),'-out',str(dst),str(src)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return dst.read_bytes()
    def bundle(self,phase,pre_sha=None,mutate=None):
        pre=phase=='preinstall';issued=NOW-60 if pre else NOW-10;backup_time=NOW-100 if pre else NOW-50;restore_time=NOW-80 if pre else NOW-30
        scope='lajur-draft-qa-'+phase
        backup={'version':1,'status':'complete','scope':scope,'target_id':TARGET,'generation':1,'archive_sha256':'c'*64,'completed_at':backup_time}
        checks=('catalog','isolation','no_authority_keys','empty_target') if pre else ('catalog','isolation','audit','drafts','no_authority_keys')
        restore={'version':1,'status':'passed','scope':scope,'source_target_id':TARGET,'source_generation':1,'restore_target_id':RESTORE,'archive_sha256':'c'*64,'completed_at':restore_time,'checks':{x:True for x in checks}}
        migration={'version':1,'status':'complete','target_id':TARGET,'generation':1,'graph_sha256':p.GRAPH,'preinstall_sha256':pre_sha,'completed_at':NOW-55}
        approval={'version':2,'purpose':'lajur-draft-qa-'+phase,'target_id':TARGET,'generation':1,'project':p.PROJECT,'environment':p.ENVIRONMENT,'service':p.SERVICE,'volume':p.VOLUME,'volume_id':p.VOLUME_ID,'database':p.DATABASE,'source_sha256':p.SOURCE,'graph_sha256':p.GRAPH,'installer_sha256':'e'*64,'config_sha256':'d'*64,'issued_at':issued,'expires_at':NOW+3600}
        if mutate:mutate(approval,backup,restore,migration)
        values={'backup':raw(backup),'restore':raw(restore)}
        approval.update(backup_sha256=digest(values['backup']),restore_sha256=digest(values['restore']))
        if not pre:
            values['migration']=raw(migration);approval.update(preinstall_sha256=pre_sha,migration_sha256=digest(values['migration']))
        values['approval']=raw(approval);values['signature']=self.sign(values['approval']);values['signer']=self.pub
        return values
    def verify(self,bundle,phase,pre_sha=None,pre_issued=None):
        return p._verify(bundle,REGISTRY,phase,binary=self.binary,binary_pin=self.binpin,signer_pin=self.pin,clock=NOW,pre_sha=pre_sha,pre_issued=pre_issued,artifact_sha='e'*64)
    def test_positive_two_phase(self):
        pre=self.bundle('preinstall');pre_sha=self.verify(pre,'preinstall')
        self.assertEqual(self.verify(self.bundle('postinstall',pre_sha),'postinstall',pre_sha,NOW-60),digest(self.bundle('postinstall',pre_sha)['approval']))
    def test_signer_and_tampering_rejected(self):
        pre=self.bundle('preinstall');pre['signature']=self.sign(pre['approval'],'two')
        with self.assertRaises(Exception):self.verify(pre,'preinstall')
        pre=self.bundle('preinstall');pre['backup']+=b' '
        with self.assertRaises(Exception):self.verify(pre,'preinstall')
        pre=self.bundle('preinstall');pre['signature']=b''
        with self.assertRaises(Exception):self.verify(pre,'preinstall')
    def test_wrong_target_expired_or_same_restore_rejected(self):
        for mutate in (lambda a,b,r,m:a.update(target_id=RESTORE),lambda a,b,r,m:a.update(expires_at=NOW-1),lambda a,b,r,m:r.update(restore_target_id=TARGET),lambda a,b,r,m:r['checks'].update(empty_target=False),lambda a,b,r,m:r.update(archive_sha256='f'*64),lambda a,b,r,m:a.update(installer_sha256='0'*64),lambda a,b,r,m:a.update(config_sha256='0'*64),lambda a,b,r,m:a.update(service='00000000-0000-4000-8000-000000000005'),lambda a,b,r,m:a.update(environment='00000000-0000-4000-8000-000000000006'),lambda a,b,r,m:a.update(volume='fixture-wrong-volume'),lambda a,b,r,m:a.update(volume_id='00000000-0000-4000-8000-000000000007'),lambda a,b,r,m:a.update(graph_sha256='0'*64),lambda a,b,r,m:b.update(generation=2),lambda a,b,r,m:b.update(completed_at=NOW-20)):
            with self.subTest(mutate=mutate),self.assertRaises(Exception):self.verify(self.bundle('preinstall',mutate=mutate),'preinstall')
    def test_postinstall_bound_to_pre_and_order(self):
        pre=self.verify(self.bundle('preinstall'),'preinstall')
        with self.assertRaises(Exception):self.verify(self.bundle('postinstall',pre),'postinstall','f'*64,NOW-60)
        with self.assertRaises(Exception):self.verify(self.bundle('postinstall',pre,lambda a,b,r,m:m.update(completed_at=NOW-61)),'postinstall',pre,NOW-60)
        with self.assertRaises(Exception):self.verify(self.bundle('postinstall',pre,lambda a,b,r,m:r['checks'].update(audit=False)),'postinstall',pre,NOW-60)
        with self.assertRaises(Exception):self.verify(self.bundle('postinstall',pre,lambda a,b,r,m:m.update(target_id=RESTORE)),'postinstall',pre,NOW-60)
    def test_signed_preinstall_reaches_only_guarded_migration(self):
        import deployment_trust_anchor as anchors
        import manual_pilot_trusted_source as trusted
        import install_draft_migrations as migration
        data=self.bundle('preinstall')
        values={'LAJUR_QA_PREINSTALL_'+name.upper()+'_B64':base64.b64encode(value).decode() for name,value in data.items()}
        source=Path('/app/SOURCE-CANDIDATE.json')
        if not source.exists():source=Path(__file__).resolve().parents[1]/'SOURCE-CANDIDATE.json'
        source_bytes=source.read_bytes();self.assertEqual(digest(source_bytes),p.SOURCE)
        with patch.dict(os.environ,values,clear=True),patch.object(p,'_read',return_value=source_bytes),patch.object(p,'_runtime_manifest',return_value='e'*64), \
             patch.object(p.time,'time',return_value=NOW),patch.object(anchors,'OPENSSL_SHA256',self.binpin), \
             patch.object(anchors,'RECOVERY_KEY_SHA256',self.pin),patch.object(trusted,'load_server_registry',return_value=REGISTRY), \
             patch.object(trusted,'_assert_qa_registry'),patch.object(migration,'check_graph',return_value=frozenset()), \
             patch.object(migration,'_install_verified') as apply:
            migration.install_first();apply.assert_called_once_with(REGISTRY,frozenset())
            apply.reset_mock();os.environ['LAJUR_QA_PREINSTALL_BACKUP_B64']=base64.b64encode(b'tampered').decode()
            with self.assertRaises(Exception):migration.install_first()
            apply.assert_not_called()

    def test_old_approval_version_cannot_authorize_beta(self):
        with self.assertRaises(Exception):
            self.verify(self.bundle('preinstall',mutate=lambda a,b,r,m:a.update(version=1)),'preinstall')
    def test_runtime_manifest_checks_every_bound_file(self):
        files={'db-bootstrap.sh':('/usr/local/bin','lajur-socket-bootstrap'),
               'db-build-smoke.sh':('/opt/lajur-private','db-build-smoke.sh'),
               'db-entrypoint.sh':('/usr/local/bin','lajur-db-entry')}
        files.update({'private/'+name:('/opt/lajur-private',name) for name in p.PRIVATE_FILES})
        contents={where:('fixture-'+name).encode() for name,where in files.items()}
        manifest=''.join(digest(contents[where])+'  '+name+'\n' for name,where in sorted(files.items())).encode()
        contents[('/opt/lajur-private','private-SHA256SUMS')]=manifest
        def read(root,name,owner,limit=0):return contents[(root,name)]
        expected_names=set(p.PRIVATE_FILES)|{'private-SHA256SUMS','db-build-smoke.sh'}
        with patch.object(p,'_read',side_effect=read),patch.object(p,'_private_names',return_value=expected_names):
            self.assertEqual(p._runtime_manifest(),digest(manifest))
            contents[('/usr/local/bin','lajur-db-entry')]=b'tampered'
            with self.assertRaises(ValueError):p._runtime_manifest()
        with patch.object(p,'_private_names',return_value=expected_names|{'unexpected.py'}):
            with self.assertRaises(ValueError):p._runtime_manifest()
    def test_missing_pin_is_denied(self):
        with self.assertRaises(Exception):p._verify(self.bundle('preinstall'),REGISTRY,'preinstall',binary=self.binary,binary_pin=None,signer_pin=self.pin,clock=NOW,artifact_sha='e'*64)
        import deployment_trust_anchor as anchor
        self.assertIsNone(anchor.RECOVERY_KEY_SHA256)
        self.assertIsNone(anchor.OPENSSL_SHA256)
if __name__=='__main__':unittest.main()
