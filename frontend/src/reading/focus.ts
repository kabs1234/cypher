type FocusLine = {
  readonly index: number;
  readonly text: string;
};

type FocusBlock = {
  readonly first_line: number;
  readonly last_line: number;
  readonly wordplay: string;
  readonly meaning: string;
};

const QUOTE_PATTERN = /[«“"]([^»”"]+)[»”"]/g;
const MIN_QUOTE_LENGTH = 2;

export function findFocusLine<TLine extends FocusLine>(
  lines: ReadonlyArray<TLine>,
  block: FocusBlock,
): TLine | undefined {
  const blockLines = lines.filter(
    (line) => line.index >= block.first_line && line.index <= block.last_line,
  );
  const quotes = [...readQuotes(block.wordplay), ...readQuotes(block.meaning)];
  const quoted = quotes
    .map((quote) => blockLines.find((line) => isQuoteOfLine(quote, normalize(line.text))))
    .find((line) => line !== undefined);
  return quoted ?? blockLines[0];
}

function readQuotes(text: string): ReadonlyArray<string> {
  return [...text.matchAll(QUOTE_PATTERN)]
    .map((match) => normalize(match[1] ?? ''))
    .filter((quote) => quote.length >= MIN_QUOTE_LENGTH);
}

function isQuoteOfLine(quote: string, lineText: string): boolean {
  return lineText.length > 0 && (lineText.includes(quote) || quote.includes(lineText));
}

function normalize(text: string): string {
  return text
    .toLowerCase()
    .replace(/[’‘`]/g, "'")
    .replace(/[^\p{L}\p{N}' ]+/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}
