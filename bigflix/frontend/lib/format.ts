type Numeric = number | null | undefined;
const valid = (n: Numeric): n is number => typeof n === 'number' && Number.isFinite(n);
const missing = '—';
export function formatInt(n: Numeric): string {
  return valid(n) ? Math.round(n).toLocaleString('vi-VN', { maximumFractionDigits: 0 }) : missing;
}
export function formatRate(n: Numeric): string {
  return valid(n) ? n.toFixed(1) : missing;
}
export function formatMB(n: Numeric): string {
  return valid(n) ? `${formatRate(n)} MB` : missing;
}
export function formatMs(n: Numeric): string {
  return valid(n) ? Math.abs(n) < 1000 ? `${Math.round(n)} ms` : `${formatRate(n / 1000)} s` : missing;
}
export function formatBytes(n: Numeric): string {
  if (!valid(n)) return missing;
  if (n === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB', 'EB', 'ZB', 'YB'];
  const index = Math.min(units.length - 1, Math.max(0, Math.floor(Math.log2(Math.abs(n)) / 10)));
  return `${(n / 1024 ** index).toFixed(1)} ${units[index]}`;
}
export function formatDuration(n: Numeric): string {
  if (!valid(n)) return missing;
  const seconds = Math.floor(Math.abs(n));
  const sign = n < 0 && seconds > 0 ? '-' : '';
  if (seconds < 60) return `${sign}${seconds} giây`;
  const minutes = Math.floor(seconds / 60);
  if (seconds < 3600) return `${sign}${formatInt(minutes)} phút ${seconds % 60} giây`;
  return `${sign}${formatInt(Math.floor(minutes / 60))} giờ ${minutes % 60} phút`;
}
