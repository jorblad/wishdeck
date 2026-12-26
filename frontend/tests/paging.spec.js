import { describe, expect, it } from 'vitest';
import { firstItems, pageSize } from '../src/utils/paging';

describe('paging', () => {
  it('uses the setting, or 50 when it makes no sense', () => {
    expect(pageSize(25)).toBe(25);
    expect(pageSize('10')).toBe(10);
    for (const value of [undefined, null, '', 0, -5, 'x']) expect(pageSize(value)).toBe(50);
  });

  it('counts items across groups and leaves out groups that are not reached', () => {
    const groups = [
      { name: 'a', items: [1, 2] },
      { name: 'b', items: [3, 4] },
      { name: 'c', items: [5] },
    ];
    expect(firstItems(groups, 3)).toEqual([
      { name: 'a', items: [1, 2] },
      { name: 'b', items: [3] },
    ]);
    expect(firstItems(groups, 9)).toEqual(groups);
  });
});
