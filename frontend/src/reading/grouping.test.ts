import { describe, expect, it } from 'vitest';

import { groupOverlapping, type Span } from './grouping';

type Item = { readonly name: string; readonly span: Span };

function item(name: string, start: number, end: number): Item {
  return { name, span: { start, end } };
}

function groupNames(items: ReadonlyArray<Item>): ReadonlyArray<ReadonlyArray<string>> {
  return groupOverlapping(items, (entry) => entry.span).map((group) =>
    group.items.map((entry) => entry.name),
  );
}

describe('groupOverlapping', () => {
  it('groups overlapping spans into one', () => {
    const groups = groupOverlapping(
      [item('pop toasters', 0, 12), item('toasters', 4, 12)],
      (entry) => entry.span,
    );

    expect(groups).toHaveLength(1);
    expect(groups[0]?.span).toEqual({ start: 0, end: 12 });
    expect(groups[0]?.items.map((entry) => entry.name)).toEqual(['pop toasters', 'toasters']);
  });

  it('keeps touching spans apart', () => {
    expect(groupNames([item('a', 0, 5), item('b', 5, 9)])).toEqual([['a'], ['b']]);
  });

  it('chains overlaps', () => {
    const groups = groupOverlapping(
      [item('c', 7, 10), item('a', 0, 4), item('b', 3, 8)],
      (entry) => entry.span,
    );

    expect(groups).toHaveLength(1);
    expect(groups[0]?.span).toEqual({ start: 0, end: 10 });
    expect(groups[0]?.items.map((entry) => entry.name)).toEqual(['a', 'b', 'c']);
  });

  it('returns nothing for no items', () => {
    expect(groupOverlapping([], (entry: Item) => entry.span)).toEqual([]);
  });
});
