"""Interchange format for Lajur contact profiles. Private fields are plain text."""
import csv
import io
import json
from uuid import uuid5

from . import kontak as k

COLUMNS = ('nomor','nama','tipe','organisasi','email','telepon','alamat','grup','status',
           *(key for key,*_ in k.TUNGGAL if key!='nomor'),'akun_utang','akun_piutang','pajak','kirim','bank')
MAX_BYTES=512*1024
MAX_ROWS=200


def safe_cell(value):
    # Protect spreadsheet consumers. A leading apostrophe is itself escaped so
    # exporting and re-importing through this format preserves the source text.
    if value.startswith("'") or value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\r','\n','\t')):
        return "'"+value
    return value


def export_data(values):
    out=io.StringIO(newline='')
    writer=csv.DictWriter(out,fieldnames=COLUMNS)
    writer.writeheader()
    for index,v in enumerate(values):
        if index>=5000 or out.tell()>8*1024*1024:
            raise k.IsianTidakValid('Ekspor melebihi batas 5.000 kontak atau 8 MB.')
        row=dict(v['detail'])
        row.update({key:v.get(key,'') for key in ('nama','organisasi','email','telepon','alamat','grup','status')})
        row['tipe']='|'.join(v['tipe'])
        for group,*_ in k.BERULANG:
            row[group]=json.dumps(row.get(group,[]),ensure_ascii=False,separators=(',',':'))
        writer.writerow({key:safe_cell(row.get(key,'')) for key in COLUMNS})
    return out.getvalue()


def parse(raw):
    if len(raw)>MAX_BYTES:
        raise k.IsianTidakValid('Batas berkas CSV adalah 512 KB.')
    results=[]
    numbers=set()
    try:
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        if tuple(reader.fieldnames or ())!=COLUMNS:
            raise k.IsianTidakValid('Gunakan header dari templat CSV Lajur.')
        for number,row in enumerate(reader,2):
            if len(results)>=MAX_ROWS:
                raise k.IsianTidakValid('Maksimal 200 kontak per impor.')
            if None in row or any(value is None for value in row.values()):
                raise ValueError
            row={key:(value[1:] if value.startswith("'") and safe_cell(value[1:])==value else value)
                 for key,value in row.items()}
            v={key:row[key].strip() for key,_,_ in k.BIDANG}
            v.update(tipe=sorted(set(row['tipe'].split('|'))),grup=row['grup'].strip(),status=row['status'])
            detail={key:row[key] for key,*_ in k.TUNGGAL}
            detail.update({key:row[key] for key in ('akun_utang','akun_piutang','pajak')})
            for group,_,fields in k.BERULANG:
                entries=json.loads(row[group] or '[]')
                if not isinstance(entries,list) or len(entries)>20: raise ValueError
                keys={key for key,*_ in fields}
                if any(type(item) is not dict or set(item)-keys or any(type(x) is not str for x in item.values()) for item in entries):
                    raise ValueError
                detail[group]=[{key:item.get(key,'') for key in keys} for item in entries]
            detail['nomor']=detail['nomor'].strip()
            ref=detail['nomor'].casefold()
            if not ref or ref in numbers: raise k.IsianTidakValid(f'Periksa nomor unik pada baris {number}.')
            numbers.add(ref)
            detail['foto']=''
            v['detail']=detail
            k.validate(v)
            k.validate_detail(v)
            results.append(v)
    except k.IsianTidakValid:
        raise
    except (csv.Error,UnicodeError,ValueError,RecursionError):
        raise k.IsianTidakValid('Format baris CSV tidak valid.') from None
    if not results:
        raise k.IsianTidakValid('CSV belum berisi kontak.')
    return results


def stable_id(company,number):
    return uuid5(company,'lajur:kontak:csv:'+number.strip().casefold())
