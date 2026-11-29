"""Explicit correction routes; legacy24 asal continues to mean Hapus only."""
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Request
from . import transfer as domain,transfer_gate as gate,web
from .produk_web import browser_form
from .persediaan_web import header
from .transfer_web import BASE,STYLE,session_for,available,waiting,editor,preview_form,save_form
router=APIRouter()


@router.get(BASE+'/{source_id}/koreksi')
def edit(request:Request,source_id:UUID):
    active=session_for(request);ident=uuid4();key=uuid4()
    blank=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(key),sumber=str(source_id),mode='seluruh',jumlah='',referensi='',fingerprint='',kontrak=25)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn) or not gate.partial_installed(conn):return waiting()
            original=domain.source(conn,source_id)
            if not original:raise HTTPException(404,'Transfer tidak tersedia.')
            values=domain.correction_values(original,key,active[1],request.cookies.get('lajur_csrf',''))
            snap,fp=domain.preview_correction(conn,ident,values);values['fingerprint']=fp
        return editor(ident,values,original=original,snap=snap,correction=True)
    return web._stream_page('Koreksi transfer gudang',active,request,load,editor(ident,blank,loading=True,correction=True),fixed=header('transfer')+STYLE)


@router.post(BASE+'/koreksi/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    return preview_form(request,ident,data,correction=True)


@router.post(BASE+'/koreksi/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    return save_form(request,ident,data,correction=True)
