/** Exact integer-minor formatting shared across financial forms. */
export function rupiah(minor:string|null){if(minor===null)return 'Belum dinilai';const raw=BigInt(minor),v=raw<0n?-raw:raw;return (raw<0n?'−':'')+'Rp'+(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+(v%100n).toString().padStart(2,'0');}
