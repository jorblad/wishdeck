const DEFAULT_PAGE_SIZE = 50;

/** The ITEMS_PER_PAGE setting as a number that can be used. */
export function pageSize(value) {
  const size = Math.floor(Number(value));
  return size >= 1 ? size : DEFAULT_PAGE_SIZE;
}

/** The first `limit` items counted across the groups, still grouped. */
export function firstItems(groups, limit) {
  const result = [];
  let left = limit;
  for (const group of groups) {
    if (left <= 0) break;
    const items = group.items.slice(0, left);
    result.push({ ...group, items });
    left -= items.length;
  }
  return result;
}
