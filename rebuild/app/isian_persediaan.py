"""Pure allowlisted inventory form parsing; no UI, database or accounting policy."""

def baca_form(data,header,item_fields,max_items,error,*,preserve_raw=()):
    if set(data)-set((*header,'aksi',*item_fields)):
        raise error('Isian formulir tidak dikenali.')
    values={}
    for name in header:
        parts=data.getlist(name)
        if len(parts)!=1 or not isinstance(parts[0],str):
            raise error('Isian formulir tidak lengkap atau berulang.')
        values[name]=parts[0] if name in preserve_raw else parts[0].strip()
    action=data.getlist('aksi')
    if len(action)>1 or any(not isinstance(v,str) for v in action):raise error('Aksi tidak valid.')
    values['aksi']=action[0] if action else 'simpan'
    if not item_fields:return values
    columns=[data.getlist(k) for k in item_fields]
    if len({len(col) for col in columns})!=1 or not 1<=len(columns[0])<=max_items or any(not isinstance(v,str) for col in columns for v in col):
        raise error(f'Isi satu sampai {max_items} baris barang lengkap.')
    values['items']=[dict(zip(item_fields,(v.strip() for v in row),strict=True)) for row in zip(*columns)]
    return values
