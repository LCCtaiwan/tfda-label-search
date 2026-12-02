import { isNumberedItemBoundary } from "./label-text.js";

// Like splitLabelText, use offsets and source.slice only. Dotted chapter numbers
// are deliberately excluded here: 1.1 / 3.2.1 are references or chapter headings.
export function splitNhiItems(source) {
  if (!source) return [];
  const markers = new Map();
  const pattern = /\(\d+\)|（\d+）|\d+[.．](?![\d.．])|[①-⑳]|[一二三四五六七八九十百]+、/gu;
  for (const match of source.matchAll(pattern)) {
    if (!isNumberedItemBoundary(source, match.index)) continue;
    const after = source.slice(match.index + match[0].length);
    if (!after.trim() || /^[\]）)】、，,。；;：:！？!?．.]/u.test(after)) continue;
    // A decimal ending in punctuation (e.g. 1.1.) is not a list marker either.
    // Boundary checking prevents starting at the trailing digit of that decimal.
    if (/^\d/u.test(match[0]) && /^\s*(?:mg\b|g\b|ml\b|mcg\b|%|毫克|公克|毫升|倍|年|公分|(?:節|項|章)(?![\p{Script=Han}]))/iu.test(after)) continue;
    markers.set(match.index, match[0]);
  }
  const starts = [...new Set([0, ...markers.keys()])].sort((a, b) => a - b);
  return starts.map((start, i) => {
    const end = starts[i + 1] ?? source.length;
    return { start, end, text: source.slice(start, end), marker: markers.get(start) ?? "" };
  });
}

// Sentence ranges include original punctuation. A line break also delimits a
// Word paragraph; numeric dots in doses, chapter numbers and list markers do not.
export function priorReviewSentences(source) {
  const ranges = [];
  let start = 0;
  function consider(end) {
    const text = source.slice(start, end);
    if (/事前審查|事前審核/u.test(text)) ranges.push({ start, end, text });
    start = end;
  }
  for (const match of source.matchAll(/[。！？!?]+[」』”）)]*|(?<!\d)\.(?!\d)|\r\n|[\r\n]/gu)) {
    consider(match.index + match[0].length);
  }
  consider(source.length);
  return ranges;
}

// Intersect the sentence ranges with a displayed slice without changing its text.
export function highlightNhiSlice(source, start, end, sentences) {
  const parts = [];
  let cursor = start;
  for (const sentence of sentences) {
    const left = Math.max(start, sentence.start);
    const right = Math.min(end, sentence.end);
    if (left >= right) continue;
    if (left > cursor) parts.push({ text: source.slice(cursor, left), highlight: false });
    parts.push({ text: source.slice(left, right), highlight: true });
    cursor = right;
  }
  if (cursor < end) parts.push({ text: source.slice(cursor, end), highlight: false });
  return parts;
}
