import {useLayoutEffect} from 'react';

/** Presentation guard only: the owning workspace retains recovery and access rules. */
export function usePurchaseShellGuard(blocked:boolean){
  useLayoutEffect(()=>{
    if(!blocked)return;
    const shell=document.querySelector('[data-purchase-shell]');if(!shell)return;
    const message=shell.querySelector<HTMLElement>('#navigation-pending');
    const guard=(event:Event)=>{
      if(!(event.target instanceof Element)||!event.target.closest('a[href]'))return;
      event.preventDefault();
      const alert=document.querySelector<HTMLElement>('#lajur-receiving [role="alert"],#lajur-purchasing [role="alert"]');
      if(message){message.textContent='Selesaikan pemeriksaan hasil atau akses di halaman ini sebelum berpindah. Kembali tidak membatalkan transaksi.';message.hidden=false;message.tabIndex=-1;message.focus({preventScroll:true});}
      else if(alert){alert.tabIndex=-1;alert.focus({preventScroll:true});}
    };
    shell.addEventListener('click',guard,true);
    return()=>{shell.removeEventListener('click',guard,true);if(message){message.hidden=true;message.textContent='';}};
  },[blocked]);
}
