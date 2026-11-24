"""Offline public pin build tests; not proof of Railway or a live DB."""
import base64
import json
from pathlib import Path
import unittest
from uuid import uuid4

import staff_release_pins as pins

ROOT = Path(__file__).resolve().parent


def document():
    v = {name: str(uuid4()) for name in pins._UUID}
    v.update({name:'a'*64 for name in pins._HASH})
    v.update(volume_name='synthetic-volume', database_host='synthetic-db.railway.internal', system_identifier='12345')
    return v


def encoded(data):
    return base64.b64encode(json.dumps(data, sort_keys=True).encode()).decode()


class Tests(unittest.TestCase):
    def test_valid_public_pins_render_only_disposable_and_registry_pins(self):
        doc = pins.parse(encoded(document()))
        files = {name:(ROOT/name).read_text() for name in ('staff_disposable_anchor.py',
            'runtime/manual_pilot_trusted_source.py','runtime/deployment_trust_anchor.py')}
        result = pins.render(doc, files, 'a'*64)
        self.assertIn("TARGET_ID = '"+doc['target_id']+"'",result['staff_disposable_anchor.py'])
        self.assertNotIn(' = None',result['staff_disposable_anchor.py'])
        self.assertIn("_QA_HOST='synthetic-db.railway.internal'",result['runtime/manual_pilot_trusted_source.py'])
        self.assertIn('RECOVERY_KEY_SHA256=None',result['runtime/deployment_trust_anchor.py'])
        self.assertIn('MIGRATION_SHA256=None',result['runtime/deployment_trust_anchor.py'])

    def test_missing_unknown_and_sensitive_fields_fail(self):
        valid=document()
        for doc in ({}, {**valid,'password':'secret'}, {k:v for k,v in valid.items() if k!='receipt_sha256'}):
            with self.subTest(keys=sorted(doc)), self.assertRaises(ValueError):pins.parse(encoded(doc))
        with self.assertRaises(ValueError):pins.parse(None)
        with self.assertRaises(ValueError):pins.parse('not-base64')

    def test_malformed_target_host_and_pins_fail(self):
        valid=document()
        for key,value in [('project','not-uuid'),('ca_sha256','X'*64),('system_identifier','0'),
                          ('database_host','attacker.example'),('database_host','bad..railway.internal'),
                          ('volume_name','../other')]:
            with self.subTest(key=key),self.assertRaises(ValueError):pins.parse(encoded({**valid,key:value}))

    def test_duplicate_keys_and_bad_executable_pin_fail(self):
        valid=document();raw=json.dumps(valid)[:-1]+', "project": "'+valid['project']+'"}'
        with self.assertRaises(ValueError):pins.parse(base64.b64encode(raw.encode()).decode())
        files = {name:(ROOT/name).read_text() for name in ('staff_disposable_anchor.py',
            'runtime/manual_pilot_trusted_source.py','runtime/deployment_trust_anchor.py')}
        with self.assertRaises(ValueError):pins.render(valid,files,'b'*64)
        files['runtime/manual_pilot_trusted_source.py']='changed'
        with self.assertRaises(ValueError):pins.render(valid,files,'a'*64)

    def test_release_image_builds_only_after_stock_guards_and_public_pins(self):
        docker=(ROOT/'Dockerfile.staff-release-review').read_text()
        self.assertIn('ARG LAJUR_PUBLIC_RELEASE_B64',docker)
        self.assertLess(docker.index('verify_build.verify_files()'),docker.index('python3 -B /build/staff_release_pins.py'))
        self.assertLess(docker.index('/build/staff_disposable_test.py'),docker.index('python3 -B /build/staff_release_pins.py'))
        self.assertIn('USER 65532:65532',docker)
        self.assertIn('ENTRYPOINT ["python3","-B","/app/staff_disposable_start.py"]',docker)
        self.assertNotIn('LAJUR_QA_MIGRATOR_PASSWORD',docker)


if __name__ == '__main__': unittest.main()
