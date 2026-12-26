import {expect,it} from 'vitest';
import {waktu} from './waktu';
it('shows the Jakarta day and minute',()=>{expect(waktu('2026-12-25T18:02:54.236165Z')).toBe('26-12-2026 01:02 WIB');expect(waktu('2026-12-25T17:00:00Z')).toBe('26-12-2026 00:00 WIB');});
