/** Amounts arrive as integer minor units (kobo). Never use floating-point arithmetic on money. */
export function formatMoney(minor: number, currency = 'NGN'): string {
  const major = minor / 100;
  try { return new Intl.NumberFormat('en-NG', {style: 'currency', currency}).format(major); } catch { return `${currency} ${major.toFixed(2)}`; }
}
export const formatDate = (value: string | null | undefined) => {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'});
};
export const label = (value: string) => value.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
