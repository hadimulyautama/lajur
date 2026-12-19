import {createRoot} from 'react-dom/client';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createBrowserRouter,RouterProvider} from 'react-router-dom';
import {ClosingApp} from './App';
const node=document.getElementById('lajur-closing-preview');
if(node){const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,refetchOnWindowFocus:false}}});const router=createBrowserRouter([{path:'*',element:<ClosingApp/>}],{basename:'/tutup-buku/pratinjau'});createRoot(node).render(<QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>);}
