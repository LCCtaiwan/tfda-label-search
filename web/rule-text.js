// Clause classes adapted from the original NHI template (docs/nhi-port.md).
// Unlike its trim/join renderer, every displayed character is an original slice.
export function ruleLineKind(line) {
  const value = line.trimStart();
  if (/^\d+(?:\.\d+){1,5}[ \t]*\.(?!\d)/u.test(value)) return "chapter-title";
  if (/^(?:\d+[.．](?!\d)|[一二三四五六七八九十百]+、)/u.test(value)) return "section";
  if (/^(?:\(\d+\)|（\d+）)/u.test(value)) return "subsection";
  if (/^(?:[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+[.、]|[IVX]+[.、]|[A-Z][.)])/u.test(value)) return "detail";
  return "";
}

export function ruleBlocks(source) {
  const starts = [];
  let paragraphBreak = false;
  for (const match of source.matchAll(/[^\r\n]*(?:\r\n|\r|\n|$)/gu)) {
    if (!match[0]) continue;
    const kind = ruleLineKind(match[0]);
    if (!match[0].trim()) { paragraphBreak = true; continue; }
    if (kind || paragraphBreak || !starts.length) {
      // Keep leading whitespace/blank lines with the first source slice.
      starts.push({ start: starts.length ? match.index : 0, kind: kind || "paragraph" });
    }
    paragraphBreak = false;
  }
  if (!starts.length && source) starts.push({ start: 0, kind: "paragraph" });
  return starts.map(({ start, kind }, i) => ({
    kind, text: source.slice(start, starts[i + 1]?.start ?? source.length),
  }));
}
