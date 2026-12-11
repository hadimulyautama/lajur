/** Announces pending reads without a visible panel or layout shift. */
export function LoadingStatus() {
  return <span role="status" style={{ position: 'absolute', width: 1, height: 1, padding: 0, margin: -1, overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap', border: 0 }}>Memuat data…</span>;
}
