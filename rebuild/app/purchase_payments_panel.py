"""Mount point of the React payment panel; it carries identity, never amounts."""
import os
from html import escape
from . import frontend_assets

def markup(kind,ident,supplier,number,*,writable,native='',**extra):
    """Return the panel, or the caller's own section while the panel is off."""
    ready=all(os.getenv(name)=='1'for name in('LAJUR_PURCHASING69_ENABLED','LAJUR_PURCHASING70_ENABLED','LAJUR_SUPPLIER_MONEY71_ENABLED'))
    bundle=frontend_assets.purchase_payments_markup()if ready else''
    if not bundle:return native
    data=dict(kind=kind,id=ident,supplier=supplier,number=number,writable='1'if writable else'0',**extra)
    return ('<div id="lajur-purchase-payments"'+''.join(' data-'+key+'="'+escape(str(value),quote=True)+'"'for key,value in data.items())+'>'
        +frontend_assets.loading_status()+'</div><noscript>'+native+'</noscript>'+bundle)
