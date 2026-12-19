import type {ComponentPropsWithoutRef} from 'react';
import './page-title.scss';

/** Keep the page name available to assistive technology without a second visual title. */
export function PageTitle({as:Heading='h1',className,...props}:ComponentPropsWithoutRef<'h1'>&{as?:'h1'|'h2'}){
 return <Heading {...props} className={['lajur-page-title',className].filter(Boolean).join(' ')}/>;
}
