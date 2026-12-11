export function formatMoney(amount, currency) {
  if (amount == null) return "—";
  return currency ? `${currency} ${amount}` : `${amount} (currency unknown)`;
}

export function formatTotals(byCurrency, field) {
  return Object.entries(byCurrency ?? {})
    .map(([currency, totals]) => formatMoney(totals[field], currency))
    .join(" · ") || "—";
}
