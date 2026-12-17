import {afterEach,expect,it,vi} from 'vitest';
import {config} from './fixtures';
const {renderRoot,createRoot}=vi.hoisted(()=>({renderRoot:vi.fn(),createRoot:vi.fn()}));
vi.mock('react-dom/client',()=>({createRoot}));
afterEach(()=>{document.body.innerHTML='';vi.clearAllMocks();vi.resetModules();});
async function entry(value:unknown){createRoot.mockReturnValue({render:renderRoot});document.body.innerHTML='<div id="lajur-dashboard">Fallback</div><script id="lajur-dashboard-config" type="application/json"></script>';document.getElementById('lajur-dashboard-config')!.textContent=JSON.stringify(value);await import('./main');}
it('mounts the actual Beranda entry with its actor, company and allowed routes',async()=>{await entry(config);expect(createRoot).toHaveBeenCalledTimes(1);expect(renderRoot).toHaveBeenCalledTimes(1);expect(renderRoot.mock.calls[0][0].props.config).toEqual(config);});
it.each([{...config,company:'invalid'},{...config,links:{sales:'https://outside.invalid/'}},{...config,links:{purchases:'/pembelian?company=other'}},{...config,links:{cash:'javascript:bad'}},{...config,cashAvailable:'true'}])('rejects unsafe or malformed mount context',async value=>{await entry(value);expect(createRoot).not.toHaveBeenCalled();expect(document.getElementById('lajur-dashboard')).toHaveTextContent('Konteks Beranda belum dapat diperiksa.');});
