import {useLayoutEffect,useState,type ReactElement} from 'react';
import {createBrowserRouter} from 'react-router-dom';
type Router=ReturnType<typeof createBrowserRouter>;
/** The one router that currently owns the address bar. */
export const active:{router:Router|null}={router:null};
/** Each tab family keeps its own base path; leaving the family releases its history listener. */
export function useWorkspaceRouter(element:ReactElement,basename:string){
 const[router]=useState(()=>createBrowserRouter([{path:'*',element}],{basename}));
 useLayoutEffect(()=>{active.router=router;return()=>{if(active.router===router)active.router=null;router.dispose();};},[router]);
 return router;
}
