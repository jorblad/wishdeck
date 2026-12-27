/** A price the way people write it in their language, e.g. "299,50 kr". */
export function formatPrice(price, currency, locale) {
  const digits = { minimumFractionDigits: Number.isInteger(Number(price)) ? 0 : 2, maximumFractionDigits: 2 };
  const code = (currency || '').trim().toUpperCase();
  if (/^[A-Z]{3}$/.test(code)) {
    return new Intl.NumberFormat(locale, { ...digits, style: 'currency', currency: code }).format(price);
  }
  // People may also type something like "kr".
  return `${new Intl.NumberFormat(locale, digits).format(price)} ${(currency || '').trim()}`.trim();
}
