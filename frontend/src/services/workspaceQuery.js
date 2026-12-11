import { useEffect, useState } from "react";

export function useRemote(loader, key) {
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    loader(key).then(data => { if (active) setResult({ key, attempt, data }); },
      error => { if (active) setResult({ key, attempt, error }); });
    return () => { active = false; };
  }, [loader, key, attempt]);
  return [result?.key === key && result.attempt === attempt ? result : null, () => setAttempt(value => value + 1)];
}

export function usePage(setParams) {
  return number => setParams(current => {
    const next = new URLSearchParams(current);
    if (number > 1) next.set("page", String(number));
    else next.delete("page");
    return next;
  });
}

const labels = {
  expected: "Expected payment amount", settlement: "Known settlement amount",
  absolute_difference: "Absolute comparable variance", unmatched: "Unmatched",
  ambiguous: "Ambiguous", matched: "Matched", unreconciled: "Not reconciled",
};

export const readable = value => labels[value] ?? value?.toLowerCase().replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase()) ?? "—";

export function submittedFilters(form) {
  return new URLSearchParams([...new FormData(form)].filter(([, value]) => value.trim()).map(([name, value]) => [name, value.trim()]));
}

export function reportTransactionUrl(query, outcome) {
  const params = new URLSearchParams(query);
  params.set("report_scope", "true");
  if (outcome && outcome !== "NOT_RECONCILED") params.set("outcome", outcome);
  return "/app/transactions?" + params;
}
