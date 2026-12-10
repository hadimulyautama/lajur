import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';
import { LotConversionBootstrap } from './App';

const node = document.getElementById('lajur-lot-conversion');
if (node) {
  const companyHint = node.dataset.companyId;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 0, refetchOnWindowFocus: false }, mutations: { retry: false } } });
  const router = createBrowserRouter([{ path: '*', element: <LotConversionBootstrap companyHint={companyHint} /> }], { basename: '/manufaktur/konversi' });
  createRoot(node).render(<QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider>);
}
