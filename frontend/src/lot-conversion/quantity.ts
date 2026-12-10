/** Base-unit quantities are decimal strings; no floating-point conversion. */
export function quantityMicros(raw: string): bigint | null {
  if (!/^\d+(?:\.\d{1,6})?$/.test(raw)) return null;
  const [whole, fraction = ''] = raw.split('.');
  return BigInt(whole) * 1_000_000n + BigInt(fraction.padEnd(6, '0'));
}

export function quantityFromMicros(value: bigint): string {
  const sign = value < 0n ? '−' : '';
  const absolute = value < 0n ? -value : value;
  const fraction = (absolute % 1_000_000n).toString().padStart(6, '0').replace(/0+$/, '');
  return sign + (absolute / 1_000_000n).toString() + (fraction ? '.' + fraction : '');
}
