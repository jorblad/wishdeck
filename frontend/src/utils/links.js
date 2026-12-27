/**
 * The link if it can be opened safely, otherwise undefined. The server cleans new
 * links in the same way, but older items may still hold other ones.
 */
export function webLink(url) {
  const link = (url || '').trim();
  if (/^https?:\/\//i.test(link)) return link;
  // A colon before a port, as in example.com:8080, does not make it a scheme.
  if (!link || /^[a-z][a-z0-9+.-]*:(?!\d)/i.test(link)) return undefined;
  return `https://${link.replace(/^\/+/, '')}`;
}
