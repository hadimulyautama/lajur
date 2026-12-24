"""Form projection only. Canonical77 replay-first writer guard is required to enable.

No posting, commit, account creation, second journal or cross-request cache.
"""
from . import purchase_defaults224 as defaults

ASSET_FIELDS={'dp':('akun_dp',),'akui':('akun_dp','akun_utang')}

def asset_options(conn,action,values,options,*,initial=False):
 fields=ASSET_FIELDS.get(action,())
 if not fields:return options
 options=dict(options);options['readonly_defaults']=fields
 try:
  # Missing mapping is an expected business error; keep the caller's snapshot usable.
  with conn.transaction():profile=defaults.resolve(conn,values['company'])
  expected={'akun_dp':profile.advance_account,'akun_utang':profile.payable_account}
  if not initial and any(values.get(key)!=expected[key]for key in fields):raise defaults.StaleDefault()
  if initial:
   for key in fields:values[key]=expected[key]
  options['default_revision']=profile.revision
 except defaults.DefaultAccountError as exc:
  options['defaults_error']=str(exc);options['defaults_status']=exc.status
 return options

def validate_asset_preview(conn,company,action,payload):
 fields=ASSET_FIELDS.get(action,())
 if not fields:return payload
 with conn.transaction():profile=defaults.resolve(conn,company)
 given={key:payload.get(key)for key in fields}
 bound=defaults.bind(profile,given,advance='akun_dp',payable='akun_utang'if action=='akui'else None)
 # Projection fills only a NEW GET form. Never silently normalize a submitted command.
 if bound!=given:raise defaults.StaleDefault()
 return payload
