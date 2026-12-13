import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
export default defineConfig({plugins:[react()],base:'/static/lajur/',build:{manifest:true,rollupOptions:{input:{picker:'src/picker-entry.tsx',reportCatalog:'src/report-catalog/main.tsx',receiving:'index.html',purchasing:'src/purchasing/main.tsx',lotConversion:'src/lot-conversion/main.tsx',salesReturns:'src/sales-returns/main.tsx',closingPreview:'src/closing-preview/main.tsx',assetAdjustment:'src/asset-adjustment/main.tsx'}}},test:{environment:'jsdom',setupFiles:['./src/test-setup.ts'],clearMocks:true}});
