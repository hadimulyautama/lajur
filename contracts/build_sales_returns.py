"""OpenAPI3.1 contract for the typed shipment-return UI/REST adapter.
Legacy invoice-return links remain existing operations; no invoice version or
monetary field is invented to fit this new intent. No runtime state is read.
"""
from copy import deepcopy
from pathlib import Path
import json
root=Path(__file__).resolve().parent
prior=json.loads((root/'openapi/purchasing-v1.json').read_text())
s={k:deepcopy(prior['components']['schemas'][k])for k in ('Id','Quantity','Minor','Fingerprint','FieldError','Error','JournalLine','Choice','PageInfo')}
def ref(name):return {'$ref':'#/components/schemas/'+name}
def string(**kw):return dict(type='string',**kw)
def nullable(v):return {'anyOf':[v,{'type':'null'}]}
def obj(properties,required=None,**kw):return dict(type='object',additionalProperties=False,properties=properties,required=list(properties)if required is None else required,**kw)
def array(v,**kw):return dict(type='array',items=v,**kw)
def page(v):return obj(dict(items=array(ref(v)),pagination=ref('PageInfo')))
date=string(format='date');revision=dict(type='integer',minimum=0,maximum=1000000)
s['DocumentAction']=string(enum=['create','update','delete'])
s['SalesReturnSourceRef']=obj(dict(kind=string(enum=['unbilled_delivery']),document_id=ref('Id'),version_id=ref('Id'),revision=dict(type='integer',minimum=1,maximum=1000000)))
s['SalesReturnItem']=obj(dict(source_id=ref('Id'),quantity=ref('Quantity'),destination_warehouse_id=ref('Id')))
s['SalesReturnFiscalEvidence']=obj(dict(reference=string(maxLength=160),document_on=string(),confirmed=dict(type='boolean')))
s['SalesReturnInput']=obj(dict(returned_on=date,items=array(ref('SalesReturnItem'),minItems=1,maxItems=1),fiscal_evidence=nullable(ref('SalesReturnFiscalEvidence'))),required=['returned_on','items'])
s['SalesReturnCommand']=obj(dict(company_id=ref('Id'),request_id=ref('Id'),document_id=ref('Id'),revision=revision,action=ref('DocumentAction'),source=ref('SalesReturnSourceRef'),reason=string(minLength=1,maxLength=1000),fingerprint=nullable(ref('Fingerprint')),input=ref('SalesReturnInput')),required=['company_id','request_id','document_id','revision','action','source','reason','input'],description='Event ID is assigned by native47. Delete includes the stored input for exact canonical comparison; source, amount, date and quantities cannot be altered as part of deletion. No client money, tax rate, account or actor is accepted. This contract restores saleable goods only; damaged/quarantine returns are held until an explicit valuation contract exists.')
s['SalesReturnApplyCommand']=deepcopy(s['SalesReturnCommand']);s['SalesReturnApplyCommand']['properties']['fingerprint']=ref('Fingerprint');s['SalesReturnApplyCommand']['required'].append('fingerprint')
s['SignedQuantity']=string(pattern=r'^-?(0|[1-9][0-9]*)(\.[0-9]{1,6})?$')
s['SignedMinor']=string(pattern=r'^-?(0|[1-9][0-9]*)$')
s['SalesReturnTotals']=obj(dict(quantity=ref('SignedQuantity'),**{k:ref('SignedMinor')for k in ('net_minor','vat_minor','gross_minor','inventory_minor','unbilled_minor')}))
s['SalesReturnJournalLeg']=obj(dict(kind=string(enum=['inverse','replacement']),lines=array(ref('JournalLine'))))
s['SalesReturnPreview']=obj(dict(fingerprint=ref('Fingerprint'),before=ref('SalesReturnTotals'),after=ref('SalesReturnTotals'),delta=ref('SalesReturnTotals'),remaining_after=ref('Quantity'),unit=string(),journal=array(ref('SalesReturnJournalLeg')),message=string()))
s['SalesReturnApplied']=obj(dict(request_id=ref('Id'),document_id=ref('Id'),event_id=ref('Id'),revision=dict(type='integer',minimum=1),number=string(minLength=1)))
s['SalesReturnStatus']=string(enum=['active','deleted'])
s['SalesReturnSummary']=obj(dict(document_id=ref('Id'),event_id=ref('Id'),revision=dict(type='integer',minimum=1),number=string(),date=date,customer=ref('Choice'),total_minor=ref('Minor'),status=ref('SalesReturnStatus'),origin=string(enum=['invoice','unbilled_delivery']),source_number=string(),detail_path=string(pattern=r'^/penjualan/')))
s['SalesReturnSourceSummary']=obj(dict(source=ref('SalesReturnSourceRef'),number=string(),date=date,customer=ref('Choice'),quantity_available=ref('Quantity'),unit=string(),available_minor=ref('Minor'),can_create=dict(type='boolean'),hold_reason=nullable(string())))
s['SalesReturnSourceIdentity']=obj(dict(source=ref('SalesReturnSourceRef'),number=string(),date=date,customer=ref('Choice'),unit=string()))
s['SalesReturnCurrentCapacity']=obj(dict(quantity_available=ref('Quantity'),available_minor=ref('Minor'),can_create=dict(type='boolean')))
s['SalesReturnSourceItem']=obj(dict(source_id=ref('Id'),label=string(),unit=string(),base_unit=string(),delivered_quantity=ref('Quantity')))
s['SalesReturnSource']=obj(dict(summary=ref('SalesReturnSourceIdentity'),current_capacity=nullable(ref('SalesReturnCurrentCapacity')),hold_reason=nullable(string()),warehouse=ref('Choice'),item=ref('SalesReturnSourceItem'),vat_minor=ref('Minor'),fiscal_evidence_required=dict(type='boolean')))
s['SalesReturnAction']=obj(dict(allowed=dict(type='boolean'),reason=nullable(string())))
s['SalesReturnActions']=obj({k:ref('SalesReturnAction')for k in ('update','delete','duplicate')})
s['SalesReturnStored']=obj(dict(summary=ref('SalesReturnSummary'),source=ref('SalesReturnSourceRef'),input=ref('SalesReturnInput'),destination_warehouse=ref('Choice'),reason=string()))
s['SalesReturnDetail']=obj(dict(document=ref('SalesReturnStored'),source=ref('SalesReturnSource'),actions=ref('SalesReturnActions')))
s['SalesReturnJournalRef']=obj(dict(id=ref('Id'),number=string(),kind=string()))
s['SalesReturnHistoryEntry']=obj(dict(event_id=ref('Id'),revision=dict(type='integer',minimum=1),action=ref('DocumentAction'),date=date,recorded_at=string(format='date-time'),actor=ref('Choice'),reason=string(),journal=array(ref('SalesReturnJournalRef'))))
for name,item in [('SalesReturnDocumentPage','SalesReturnSummary'),('SalesReturnSourcePage','SalesReturnSourceSummary'),('SalesReturnHistoryPage','SalesReturnHistoryEntry'),('ChoicePage','Choice')]:s[name]=page(item)
def response(schema,description='Success'):return dict(description=description,content={'application/json':{'schema':ref(schema)}})
def parameter(name,schema,location='query',required=False):return dict(name=name,**{'in':location},required=required,schema=schema)
paging=[parameter('page',dict(type='integer',minimum=1,maximum=100000,default=1)),parameter('per_page',dict(type='integer',enum=[10,20,50,100],default=20))]
search=[parameter('q',string(maxLength=160,default=''))]
pathid=[parameter('id',ref('Id'),'path',True)]
errors={str(code):response('Error',desc)for code,desc in [(400,'Invalid request'),(403,'Company access changed or unavailable'),(404,'Not found in current company'),(409,'Source/revision/stock conflict; retain input'),(422,'Validation or fiscal evidence required'),(503,'Exact runtime unavailable; no success confirmed')]}
base='/api/v1/sales/returns';paths={}
def get(path,operation,schema,params):paths[base+path]={'get':dict(operationId=operation,security=[{'session':[]}],parameters=params,responses={'200':response(schema),**deepcopy(errors)})}
def post(path,operation,input_schema,output_schema):paths[base+path]={'post':dict(operationId=operation,security=[{'session':[]}],requestBody=dict(required=True,content={'application/json':{'schema':ref(input_schema)}}),responses={'200':response(output_schema),**deepcopy(errors)})}
get('/documents','salesReturnDocuments','SalesReturnDocumentPage',search+paging+[parameter('status',ref('SalesReturnStatus'))])
get('/documents/{id}','salesReturnDocument','SalesReturnDetail',pathid)
get('/documents/{id}/history','salesReturnHistory','SalesReturnHistoryPage',pathid+paging)
get('/sources','salesReturnSources','SalesReturnSourcePage',search+paging)
get('/sources/{id}','salesReturnSource','SalesReturnSource',pathid+[parameter('excluding_document',ref('Id'))])
get('/choices','salesReturnWarehouseChoices','ChoicePage',search+paging+[parameter('selected',ref('Id'))])
post('/requests/status','salesReturnRequestStatus','SalesReturnApplyCommand','SalesReturnApplied')
post('/preview','salesReturnPreview','SalesReturnCommand','SalesReturnPreview')
post('/commands','salesReturnApply','SalesReturnApplyCommand','SalesReturnApplied')
value=dict(openapi='3.1.1',info=dict(title='Lajur Sales Returns',version='1.0.0',description='Typed UI/REST adapter to canonical native47/50 return posting. Shipment-return create/update/delete and exact receipt recovery; legacy invoice-return detail remains linked. No direct journal, tax or stock amount is accepted.'),servers=[{'url':'/'}],paths=paths,components=dict(securitySchemes={'session':dict(type='apiKey',**{'in':'cookie'},name='lajur_session')},schemas=s))
for path in value['paths'].values():
 for method,operation in path.items():
  params=operation.setdefault('parameters',[])
  params.append(parameter('X-Lajur-Company',ref('Id'),'header',True))
  if method=='post':params.append(parameter('X-CSRF-Token',string(minLength=1),'header',True))
out=root/'openapi/sales-returns-v1.json';out.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');print('Generated',out.relative_to(root.parent))
