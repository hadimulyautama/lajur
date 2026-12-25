import type {components} from '../api/purchase-documents.generated';
import {request,type Session} from '../receiving/api';
export type Schema=components['schemas'];
export type Status=Schema['DocumentStatus'];
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,'/api/v1/purchasing/documents');
export const STATUSES:Record<Status,string>={tercatat:'Tercatat',disetujui:'Disetujui',ditolak:'Ditolak',dibatalkan:'Dibatalkan',dihapus:'Dihapus',dipesan:'Pemesanan sudah dibuat'};
export const statusOf=(value:string|null):Status|'semua'=>value&&Object.hasOwn(STATUSES,value)?value as Status:'semua';
