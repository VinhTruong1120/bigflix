export function displayTitle(raw: string): string {
  const title = raw.replace(/ \(\d{4}\)$/, '');
  return title.replace(/^([^()]+?), (The|An|A)(?= \(|$)/, '$2 $1');
}
