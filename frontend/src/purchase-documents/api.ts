import type {components} from '../api/purchase-documents.generated';
import {request,type Session} from '../receiving/api';
export type Schema=components['schemas'];
export type Status=Schema['DocumentStatus'];
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,'/api/v1/purchasing/documents');
export type Kind=Schema['DocumentKind'];
export const STATUSES:Record<Status,string>={tercatat:'Tercatat',disetujui:'Disetujui',ditolak:'Ditolak',dibatalkan:'Dibatalkan',dihapus:'Dihapus',dipesan:'Pemesanan sudah dibuat',belum_diterima:'Belum diterima',diterima_sebagian:'Diterima sebagian',selesai:'Selesai'};
/** A quote follows a decision; an order follows its goods. */
export const KIND_STATUSES:Record<Kind,Status[]>={penawaran:['tercatat','disetujui','ditolak','dibatalkan','dihapus','dipesan'],pesanan:['belum_diterima','diterima_sebagian','selesai','dibatalkan']};
export const statusOf=(kind:Kind,value:string|null):Status|'semua'=>KIND_STATUSES[kind].includes(value as Status)?value as Status:'semua';
export type AssetStage=Schema['AssetStage'];
export type AssetStatus=Schema['AssetStatus'];
const ended={dibatalkan:'Dibatalkan',dihapus:'Dihapus'} as const;
export const ASSET_STATUSES:Record<AssetStatus,string>={...STATUSES,...ended,belum_diterima:'Belum diterima',diterima:'Diterima',penerimaan_dibatalkan:'Penerimaan dibatalkan',siap_ditagih:'Siap ditagih',belum_dibayar:'Belum dibayar',sebagian:'Dibayar sebagian',lunas:'Lunas'};
/** Filter choices per stage, in the order the document moves through it. */
export const ASSET_STAGES:Record<AssetStage,{title:string;statuses:AssetStatus[]}>={
 penawaran:{title:'Penawaran',statuses:['tercatat','disetujui','dipesan','ditolak','dibatalkan','dihapus']},
 pemesanan:{title:'Pemesanan',statuses:['disetujui','dibatalkan','dihapus']},
 penerimaan:{title:'Penerimaan',statuses:['belum_diterima','diterima','penerimaan_dibatalkan','dibatalkan','dihapus']},
 tagihan:{title:'Tagihan & Pembayaran',statuses:['belum_diterima','penerimaan_dibatalkan','siap_ditagih','belum_dibayar','sebagian','lunas','dibatalkan','dihapus']},
};
export const assetStageOf=(value:string|null):AssetStage=>value&&Object.hasOwn(ASSET_STAGES,value)?value as AssetStage:'penawaran';
export const assetStatusLabel=(stage:AssetStage,status:AssetStatus)=>stage==='pemesanan'&&status==='disetujui'?'Pemesanan tercatat':ASSET_STATUSES[status];
