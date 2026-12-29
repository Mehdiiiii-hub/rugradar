export const short = address => (address ? `${address.slice(0, 4)}…${address.slice(-4)}` : '');

export const percent = (share, digits) =>
  `${(share * 100).toFixed(digits ?? (share > 0 && share < 0.1 ? 1 : 0))}%`;

export const dollars = value =>
  new Intl.NumberFormat('en-US', {
    style: 'currency', currency: 'USD', notation: value >= 10_000 ? 'compact' : 'standard', maximumFractionDigits: value >= 10_000 ? 1 : 0
  }).format(value);

export const when = seconds =>
  new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' }).format(seconds * 1000);

export const ago = (from, to) => {
  // Each unit starts at two, so none of them is ever singular.
  const seconds = to - from;
  if (seconds < 120) return `${seconds} seconds`;
  if (seconds < 7200) return `${Math.floor(seconds / 60)} minutes`;
  if (seconds < 172_800) return `${Math.floor(seconds / 3600)} hours`;
  return `${Math.floor(seconds / 86_400)} days`;
};

export const solscan = address => `https://solscan.io/account/${address}`;
export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
