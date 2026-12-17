import {createElement} from 'react';

/** Empty presentation only. The authenticated host owns route and access. */
export function SettingsEmpty(){
  return createElement(
    'section',
    {className:'panel', 'aria-label':'Pengaturan', style:{minWidth:0,maxWidth:'100%',overflowWrap:'anywhere' as const}},
    createElement('p',{className:'empty',role:'status'},'Belum ada pengaturan yang tersedia.')
  );
}
