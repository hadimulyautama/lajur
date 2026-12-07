"""Read-only evidence/date readiness contract; no accounting or schedule writer."""
from . import aset_adapter62 as release62
from dataclasses import dataclass
from datetime import date
from uuid import UUID
import re

@dataclass(frozen=True)
class Evidence:
    company:UUID
    acquisition:UUID
    asset:UUID
    supplier:UUID
    number:str=''
    document_digest:str=''
    handed_over:date|None=None
    evidence_received:date|None=None
    status:str='belum_ada'
    reviewer:UUID|None=None
    control:str='belum_jelas'
    review_reference:str=''

@dataclass(frozen=True)
class Dates:
    arrived:date|None
    ready:date|None
    invoice:date|None
    recognition_input:date|None
    mode:str
    start_input:date|None


def validate(evidence,dates,*,company,acquisition,asset,supplier,today,open_day):
    """Check explicit fixture inputs. Never infer recognition/start or legal control."""
    errors=[];holds=[]
    if(evidence.company,evidence.acquisition,evidence.asset,evidence.supplier)!=(company,acquisition,asset,supplier):errors.append('Sumber bukti berbeda perusahaan, pembelian, aset atau pemasok.')
    if evidence.status not in ('belum_ada','menunggu_verifikasi','diterima','ditolak')and not release62.token(evidence.status,'diterima','diterima_sintetis'):errors.append('Status bukti tidak sah.')
    if evidence.control!='belum_jelas'and not release62.token(evidence.control,'terverifikasi','terverifikasi_skenario'):errors.append('Status penguasaan tidak sah.')
    if dates.mode not in ('dengan','tanpa'):errors.append('Pilihan penyusutan tidak sah.')
    for name,value in (('tiba',dates.arrived),('siap',dates.ready),('BAST',evidence.handed_over),('bukti diterima',evidence.evidence_received),('invoice',dates.invoice),('pengakuan',dates.recognition_input)):
        if value and(type(value)is not date or value>today):errors.append('Tanggal '+name+' bukan fakta sah saat ini.')
    if evidence.handed_over and evidence.evidence_received and evidence.evidence_received<evidence.handed_over:errors.append('Penerimaan bukti mendahului tanggal serah terima; perlu koreksi/penjelasan berjejak.')
    complete=bool(evidence.number.strip()and re.fullmatch('[0-9a-f]{64}',evidence.document_digest)and evidence.handed_over and evidence.evidence_received and evidence.reviewer and evidence.review_reference.strip())
    clear=release62.token(evidence.status,'diterima','diterima_sintetis')and release62.token(evidence.control,'terverifikasi','terverifikasi_skenario')and complete
    if not clear:holds.append('BAST diterima dan penguasaan belum terverifikasi; jangan menetapkan pengakuan.')
    if dates.arrived is None:holds.append('Tanggal tiba fisik belum dicatat; kontrak skenario penerimaan belum lengkap.')
    if dates.invoice is None:holds.append('Invoice sumber belum tersedia.')
    elif dates.arrived and dates.invoice<dates.arrived:holds.append('Invoice sebelum kedatangan ditahan untuk keputusan Finance.')
    if dates.recognition_input is None:holds.append('Tanggal pengakuan harus diisi eksplisit; tidak diambil dari tiba atau BAST.')
    else:
        if clear and dates.recognition_input<evidence.handed_over:holds.append('Usulan pengakuan mendahului serah terima yang diverifikasi.')
        if dates.invoice and dates.recognition_input<dates.invoice:holds.append('Usulan pengakuan mendahului invoice pada skenario tahap pertama.')
        if not open_day(dates.recognition_input):holds.append('Periode usulan pengakuan tidak terbuka; jangan menggeser tanggal otomatis.')
    start=dates.start_input
    if dates.mode=='tanpa':
        depreciation='Tanpa Penyusutan'
        if start:errors.append('Tanpa Penyusutan tidak menerima tanggal mulai.')
    elif start is None:depreciation='Belum Dimulai'
    elif start>today:depreciation='Tanggal mulai usulan di masa depan — tanpa entri'
    else:depreciation='Tanggal mulai usulan eksplisit — belum disimpan'
    if start and dates.mode=='dengan':
        if dates.arrived is None or start<dates.arrived:holds.append('Usulan mulai sebelum kedatangan/bukti lengkap ditahan.')
        if not clear:holds.append('Usulan mulai ditahan sampai bukti/penguasaan jelas dan aturan Finance ditetapkan.')
        if dates.ready is None or start<dates.ready:holds.append('Kesiapan berbeda dari kedatangan; Finance perlu menentukan perlakuannya.')
        if not open_day(start):holds.append('Periode usulan mulai belum terbuka; tanpa posting atau backdate otomatis.')
    return dict(errors=errors,holds=holds,scenario_inputs_complete=not(errors or holds),depreciation_status=depreciation,
                recognition_saved=None,start_saved=None,depreciation_entries=0,posting_allowed=False,
                note='Pratinjau validasi saja. Tidak menyimpan bukti, tanggal pengakuan, jadwal buku/fiskal atau jurnal; persetujuan kebijakan Finance tetap terpisah.')
