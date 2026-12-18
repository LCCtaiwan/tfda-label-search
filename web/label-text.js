// A list can begin at a paragraph/sentence boundary, never inside a reference.
export function isNumberedItemBoundary(source, offset) {
  return /(?:^|[\r\n。；;：:！？!?])\s*$/u.test(source.slice(0, offset));
}

// Offsets only: every output character is sliced from the original, never rewritten.
export function splitLabelText(source) {
  const starts = new Set([0]);
  const markers = new Map();
  const pattern = /\d+(?:\.\d+)+(?![\d.])(?=\s|[\p{Script=Han}])|[（(]\d+[）)]|\d+[.．](?!\d)(?=\s|[\p{Script=Han}])|[一二三四五六七八九十百]+、/gu;
  for (const match of source.matchAll(pattern)) {
    // Only a paragraph/sentence boundary can introduce an item, never a reference.
    if (!isNumberedItemBoundary(source, match.index)) continue;
    const after = source.slice(match.index + match[0].length);
    if (/^[\]）)】、，,。；;：:！？!?．.]/u.test(after)) continue;
    // Do not mistake decimal doses, percentages, dates or references for titles.
    if (/^\d/u.test(match[0]) && /^\s*(?:mg\b|g\b|m[lL]\b|mcg\b|%|毫克|公克|毫升|倍|年|公分|(?:節|項|章)(?![\p{Script=Han}]))/iu.test(after)) continue;
    starts.add(match.index);
    markers.set(match.index, match[0]);
  }
  for (const match of source.matchAll(/\r?\n+/gu)) starts.add(match.index + match[0].length);
  // Long plain paragraphs may lack any markup. Break only after complete sentences.
  const boundaries = [...starts].sort((a, b) => a - b);
  const offsets = [];
  for (const [i, start] of boundaries.entries()) {
    offsets.push(start);
    const end = boundaries[i + 1] ?? source.length;
    let last = start;
    if (end - start <= 180) continue;
    for (const match of source.slice(start, end).matchAll(/[。！？][」』）】”]*/gu)) {
      const next = start + match.index + match[0].length;
      if (next - last >= 85 && end - next >= 35) {
        offsets.push(next);
        last = next;
      }
    }
  }
  return offsets.map((start, i) => {
    const text = source.slice(start, offsets[i + 1] ?? source.length);
    const marker = markers.get(start) || "";
    const heading = /^\d+\.\d/u.test(marker) && text.trim().length <= 60
      && !/[。；;！？!?]/u.test(text);
    return { text, marker, heading };
  }).filter(part => part.text);
}

export const QUICK_CHAPTERS = [
  { label: "適應症", matches: /適應症/u },
  { label: "用法用量", matches: /用法[及與、／/\s]*用量|用量[及與、／/\s]*用法/u },
  { label: "禁忌", matches: /禁忌/u },
  { label: "警語", matches: /警語|^(?:\d+\s*)?(?:使用)?注意事項/u },
  { label: "特殊族群", matches: /特殊族群|[腎肝](?:臟)?功能(?:不全|障礙|受損)?/u },
  { label: "交互作用", matches: /交互作用/u },
];

export function sectionTitle(section, index) {
  return section.path?.length ? section.path.join(" › ")
    : [section.number, section.title].filter(Boolean).join(" ") || `章節 ${index + 1}`;
}
