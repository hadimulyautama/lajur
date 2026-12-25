"""Versioned frontend assets; missing/disabled enhancement keeps native forms."""
from functools import lru_cache
from html import escape
import json
import os
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

def loading_status(marker=''):
    # Clipped rather than display:none: assistive technology still receives the
    # status and legacy Back/scroll restoration waits until the data is ready.
    identity=(' id="'+escape(marker,quote=True)+'"')if marker else''
    return '<span'+identity+' role="status" style="position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0">Memuat data…</span>'

router=APIRouter()
PREFIX='/static/lajur/'
SAFE_SUFFIXES={'.js':'text/javascript','.css':'text/css'}

def configured_root():
    explicit=os.environ.get('LAJUR_FRONTEND_DIST')
    if explicit:return Path(explicit).resolve()
    base=Path(__file__).resolve()
    candidates=[base.parents[1]/'frontend'/'dist',base.parents[2]/'frontend'/'dist']
    return next((p for p in candidates if (p/'.vite'/'manifest.json').is_file()),candidates[0])

# Every explicit entry plus the default picker alias must fit together.
# Cache immutable compiled-file metadata only; no tenant/business result.
@lru_cache(maxsize=32)
def artifact(entry_name="src/picker-entry.tsx"):
    if entry_name not in ("src/picker-entry.tsx","index.html","src/purchasing/main.tsx","src/lot-conversion/main.tsx","src/sales-returns/main.tsx","src/closing-preview/main.tsx","src/report-catalog/main.tsx","src/asset-adjustment/main.tsx","src/canonical-reports/main.tsx","src/settings/main.tsx","src/dashboard/main.tsx","src/purchasing-entry/main.tsx","src/expenses/main.tsx","src/sales-documents/main.tsx","src/purchase-payments/main.tsx","src/cash-bank/main.tsx","src/asset-register/main.tsx"):return None
    root=configured_root()
    try:
        manifest=json.loads((root/'.vite'/'manifest.json').read_text())
        entry=manifest[entry_name]
        seen=set();scripts=set();styles=set()
        def collect(key):
            if key in seen:return
            seen.add(key)
            row=manifest[key]
            if not isinstance(row,dict):raise ValueError('Invalid manifest')
            scripts.add(row['file'])
            styles.update(row.get('css',[]))
            for name in row.get('imports',[]):collect(name)
        collect(entry_name)
        paths={}
        for name in scripts|styles:
            if not isinstance(name,str)or not name.startswith('assets/')or Path(name).suffix not in SAFE_SUFFIXES:raise ValueError('Invalid asset name')
            resolved=(root/name).resolve()
            if not resolved.is_relative_to(root)or not resolved.is_file():raise ValueError('Missing asset')
            paths[name]=resolved
        return entry['file'],tuple(sorted(styles)),paths
    except(OSError,ValueError,KeyError,TypeError):return None

def markup():
    if os.environ.get('LAJUR_SEARCHSELECT_ENABLED')!='1':return ''
    assets=artifact()
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def receiving_markup():
    if os.environ.get('LAJUR_RECEIVING_ENABLED')!='1':return ''
    assets=artifact('index.html')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def purchasing_markup():
    if os.environ.get('LAJUR_PURCHASING69_ENABLED')!='1':return ''
    assets=artifact('src/purchasing/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def lot_conversion_markup():
    if os.environ.get('LAJUR_PHYSICAL_LOTS72_ENABLED')!='1':return ''
    assets=artifact('src/lot-conversion/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def sales_returns_markup():
    if os.environ.get('LAJUR_SALES_RETURN74_ENABLED')!='1':return ''
    assets=artifact('src/sales-returns/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def closing_preview_markup():
    if os.getenv('LAJUR_CLOSING_PREVIEW_ENABLED')!='1':return ''
    assets=artifact('src/closing-preview/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def report_catalog_markup():
    assets=artifact('src/report-catalog/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def asset_adjustment_markup():
    if os.getenv('LAJUR_ASSET_ADJUSTMENT76_ENABLED')!='1':return ''
    assets=artifact('src/asset-adjustment/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def canonical_reports_markup():
    if os.getenv('LAJUR_REPORTS76_ENABLED')!='1':return ''
    assets=artifact('src/canonical-reports/main.tsx')
    if assets is None:return ''
    script,styles,_=assets
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'


def settings_markup():
    value=artifact('src/settings/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

@router.get(PREFIX+'{name:path}')
def asset(name:str):
    paths={}
    for entry_name in ('src/picker-entry.tsx','index.html','src/purchasing/main.tsx','src/lot-conversion/main.tsx','src/sales-returns/main.tsx','src/closing-preview/main.tsx','src/report-catalog/main.tsx','src/asset-adjustment/main.tsx','src/canonical-reports/main.tsx','src/settings/main.tsx','src/dashboard/main.tsx','src/purchasing-entry/main.tsx','src/expenses/main.tsx','src/sales-documents/main.tsx','src/purchase-payments/main.tsx','src/cash-bank/main.tsx','src/asset-register/main.tsx'):
        assets=artifact(entry_name)
        if assets:paths.update(assets[2])
    path=paths.get(name)
    if path is None:raise HTTPException(404,'Berkas tidak tersedia.')
    return FileResponse(path,media_type=SAFE_SUFFIXES[path.suffix],headers={'Cache-Control':'public,max-age=31536000,immutable','X-Content-Type-Options':'nosniff'})

def dashboard_markup():
    value=artifact('src/dashboard/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def purchase_documents_markup():
    # Every goods-purchasing tab shares one workspace bundle.
    value=artifact('src/purchasing/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def expenses_markup():
    # The three expense tabs share one workspace bundle.
    value=artifact('src/expenses/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def sales_documents_markup():
    # The sales lists share one workspace bundle.
    value=artifact('src/sales-documents/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def purchase_payments_markup():
    # The payment panel inside order, direct invoice and asset details.
    value=artifact('src/purchase-payments/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def cash_bank_markup():
    # The cash and bank tabs share one workspace bundle.
    value=artifact('src/cash-bank/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def asset_register_markup():
    # The asset register list.
    value=artifact('src/asset-register/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'

def purchase_entry_markup():
    value=artifact('src/purchasing-entry/main.tsx')
    if value is None:return ''
    script,styles,_=value
    return ''.join('<link rel="stylesheet" href="'+escape(PREFIX+name,quote=True)+'">'for name in styles)+'<script type="module" src="'+escape(PREFIX+script,quote=True)+'"></script>'
