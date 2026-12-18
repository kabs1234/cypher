export type Span = { readonly start: number; readonly end: number };

export type Group<TItem> = {
  readonly span: Span;
  readonly items: ReadonlyArray<TItem>;
};

export function groupOverlapping<TItem>(
  items: ReadonlyArray<TItem>,
  spanOf: (item: TItem) => Span,
): ReadonlyArray<Group<TItem>> {
  const sorted = [...items].sort((first, second) => spanOf(first).start - spanOf(second).start);
  return sorted.reduce<ReadonlyArray<Group<TItem>>>((groups, item) => {
    const span = spanOf(item);
    const last = groups.at(-1);
    if (last && span.start < last.span.end) {
      const merged = {
        span: { start: last.span.start, end: Math.max(last.span.end, span.end) },
        items: [...last.items, item],
      };
      return [...groups.slice(0, -1), merged];
    }
    return [...groups, { span, items: [item] }];
  }, []);
}
