// Buildable independent React entry. Host mount/ingress stays held until combined seal.
import React from 'react';import{createRoot}from'react-dom/client';import{QueryClient,QueryClientProvider}from'@tanstack/react-query';
import{AssetAdjustmentApp}from'./App';import{uuid}from'../components/exactRecovery';import'bootstrap/dist/css/bootstrap.min.css';
const element=document.getElementById('lajur-asset-adjustment-app');
if(element){const company=element.dataset.companyId,acquisition=element.dataset.acquisitionId,asset=element.dataset.assetId;if(uuid(company)&&uuid(acquisition))createRoot(element).render(<React.StrictMode><QueryClientProvider client={new QueryClient()}><AssetAdjustmentApp expectedCompany={company} acquisitionId={acquisition} assetId={uuid(asset)?asset:undefined} canEdit={element.dataset.assetEditable==='1'}/></QueryClientProvider></React.StrictMode>);else element.textContent='Sumber aset belum dapat diverifikasi.';}
