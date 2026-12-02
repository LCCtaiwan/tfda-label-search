// Shared by the static builder and browser. Rule text never enters the catalog.
export function chapterTokens(value) {
  if (!value.trim()) return [];
  return [...new Set(value.split(/[,;，；、]/u).map(raw => {
    const token = raw.replace(/\s+/gu, "").replace(/\.$/u, "");
    if (!/^\d{1,2}(?:\.\d{1,3}){1,5}$/u.test(token)) throw new Error(`無法辨識健保給付章節：${value}`);
    return token;
  }))];
}

export function validateRules(payload) {
  const meta = payload?.meta;
  const parsed = new Date(`${meta?.version_date}T00:00:00Z`);
  if (payload?.schema_version !== 1 || !payload.chapters || !meta
    || !/^\d{4}-\d{2}-\d{2}$/u.test(meta.version_date ?? "")
    || Number.isNaN(parsed.valueOf()) || parsed.toISOString().slice(0, 10) !== meta.version_date
    || !/^[a-f0-9]{64}$/u.test(meta.docx_sha256 ?? "")
    || !Object.keys(payload.chapters).length) throw new Error("健保規定版本資料不完整");
  const version = /^(\d{3})[.\-/](\d{1,2})[.\-/](\d{1,2})$/u.exec(meta.version ?? "");
  if (!version || `${Number(version[1]) + 1911}-${version[2].padStart(2, "0")}-${version[3].padStart(2, "0")}` !== meta.version_date) {
    throw new Error("健保規定版本日期不一致");
  }
  for (const [number, rule] of Object.entries(payload.chapters)) {
    const matched = rule?.matchedChapter || number;
    if (chapterTokens(number)[0] !== number || chapterTokens(matched)[0] !== matched
      || (matched !== number && !number.startsWith(`${matched}.`))
      || typeof rule?.text !== "string" || !rule.text.trim()
      || !new RegExp(`^\\s*${matched.replaceAll(".", "\\.")}(?:\\.(?!\\d)|(?=\\s|$))`, "u").test(rule.text)) {
      throw new Error(`健保規定章節原文缺漏：${number}`);
    }
  }
  return payload;
}

export function validateNhiStatus(payload) {
  const state = payload?.nhi_rules_status;
  const error = payload?.nhi_rules_last_error;
  const checked = payload?.nhi_rules_last_checked_at;
  if (payload?.schema_version !== 1 || !["ready", "failed"].includes(state)
    || typeof error !== "string" || (state === "failed") !== Boolean(error.trim())
    || typeof checked !== "string" || !/(?:Z|[+-]\d{2}:\d{2})$/u.test(checked)
    || Number.isNaN(Date.parse(checked))) throw new Error("健保更新狀態格式錯誤");
  return { nhi_rules_status: state, nhi_rules_last_error: error, nhi_rules_last_checked_at: checked };
}
