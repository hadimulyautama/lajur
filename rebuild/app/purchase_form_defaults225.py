"""Form projection only. Canonical77 replay-first writer guard is required to enable.

No posting, commit, account creation, second journal or cross-request cache.
"""
from . import purchase_defaults224 as defaults
from uuid import UUID

ASSET_FIELDS={'dp':('akun_dp',),'akui':('akun_dp','akun_utang')}

def asset_profile(conn,company,action,*,document=None):
 """Existing recognized receipts bind invoice accounts; new recognition uses current defaults.

 The public native reader owns scope/history. No direct77 table read or write.
 Missing historical metadata fails closed instead of silently taking new defaults.
 """
 expected=UUID(str(company))
 if action=='akui'and document is not None:
  doc=UUID(str(document))
  try:
   with conn.transaction():
    row=conn.execute('SELECT lajur.baca_serah_terima_aset77(%s,CURRENT_DATE)',(doc,)).fetchone()
  except Exception as exc:
   if getattr(exc,'sqlstate',None)!='P0002':
    if getattr(exc,'sqlstate',None)=='P0003':raise defaults.InvalidDefault()from None
    defaults._error(exc)
  else:
   data=row[0]if row else None
   if type(data)is not dict:raise defaults.DefaultAccountError()
   try:
    actual=(UUID(data['company_id']),UUID(data['document_id']));UUID(data['receipt_id'])
   except(KeyError,ValueError,TypeError,AttributeError):raise defaults.DefaultAccountError()from None
   if actual!=(expected,doc):raise defaults.AccessDenied()
   profile=data.get('invoice_accounts')
   if type(profile)is not dict or set(profile)!={'company_id','revision','advance_account','payable_account'}:raise defaults.DefaultAccountError()
   try:profile_company=UUID(profile['company_id'])
   except(ValueError,TypeError,AttributeError):raise defaults.DefaultAccountError()from None
   if profile_company!=expected:raise defaults.AccessDenied()
   if type(profile['revision'])is not int or not 1<=profile['revision']<=2147483647:raise defaults.DefaultAccountError()
   if not defaults._code(profile['advance_account'])or not defaults._code(profile['payable_account'])or profile['advance_account']==profile['payable_account']:raise defaults.DefaultAccountError()
   return defaults.Defaults(expected,profile['revision'],profile['advance_account'],profile['payable_account'])
 return defaults.resolve(conn,expected)


def asset_options(conn,action,values,options,*,initial=False,document=None):
 fields=ASSET_FIELDS.get(action,())
 if not fields:return options
 options=dict(options);options['readonly_defaults']=fields
 try:
  # Missing mapping is an expected business error; keep the caller's snapshot usable.
  with conn.transaction():profile=asset_profile(conn,values['company'],action,document=document)
  expected={'akun_dp':profile.advance_account,'akun_utang':profile.payable_account}
  if not initial and any(values.get(key)!=expected[key]for key in fields):raise defaults.StaleDefault()
  if initial:
   for key in fields:values[key]=expected[key]
  options['default_revision']=profile.revision
 except defaults.DefaultAccountError as exc:
  options['defaults_error']=str(exc);options['defaults_status']=exc.status
 return options

def validate_asset_preview(conn,company,action,payload,*,document=None):
 fields=ASSET_FIELDS.get(action,())
 if not fields:return payload
 with conn.transaction():profile=asset_profile(conn,company,action,document=document)
 given={key:payload.get(key)for key in fields}
 bound=defaults.bind(profile,given,advance='akun_dp',payable='akun_utang'if action=='akui'else None)
 # Projection fills only a NEW GET form. Never silently normalize a submitted command.
 if bound!=given:raise defaults.StaleDefault()
 return payload
