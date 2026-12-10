"""Genuine app principals in the single approved isolated physical72 fixture."""
import json,subprocess
from pathlib import Path
from native_client import Client as NativeClient,ROOT,DOCKER,literal
class Client(NativeClient):
    def __init__(self, manifest_path=None):
        qa=(ROOT/'docs/qa/paket-pemasok-lot71').resolve()
        path=(qa/'LOT72-FIXTURE-CURRENT.json')if manifest_path is None else Path(manifest_path).resolve()
        if path.parent!=qa or path.suffix!='.json':raise ValueError('Manifest must be a JSON file in the approved synthetic QA folder')
        m=json.loads(path.read_text())
        assert m['status']=='PASS_SYNTHETIC72_BACKUP_RESTORE_INSTALL'
        assert m['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5' and m['database'].startswith('lajur_lot72_')
        assert subprocess.check_output(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',m['container']]).strip()==b'none'
        self.manifest=m
        raw=subprocess.check_output(DOCKER+['exec',m['container'],'cat','/tmp/lajur-native68/runtime71/auth.private.json'])
        self._auth=json.loads(raw);raw=None
        self.identity=self.sql("SELECT jsonb_build_object('database',current_database(),'session',session_user,'effective',current_user,'company',k.perusahaan_id,'actor',k.pengguna_id,'module',lajur.registri_lot_fisik72(),'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'today',(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date)FROM lajur.konteks()k;")
        i=self.identity;assert i['database']==m['database'] and i['module']==m['module'][1] and i['session']==i['effective']=='lajur_pilot_a' and i['tls']is True
    def read_lot(self,kind,who='a',**kw):
        p=dict(company_id=self.identity['company'],id=None,document_revision=None,warehouse_id=None,product_id=None,q='',page=1,per_page=20)|kw
        return self.sql('SELECT lajur.baca_konversi_lot72('+literal(kind)+','+literal(json.dumps(p))+'::jsonb);',who)
    def lot_command(self,op,body,who='a'):
        names={'preview':'pratinjau_konversi_lot72','apply':'simpan_konversi_lot72','cancel':'batalkan_permintaan_konversi_lot72'}
        return self.sql('SELECT lajur.'+names[op]+'('+literal(json.dumps(body))+'::jsonb);',who)
