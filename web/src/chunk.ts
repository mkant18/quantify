import type { AnalyzeResponse } from './api'

// The hosted API has about one CPU per call, so a long contract is sent in parts that run on separate instances at once.
// Parts break only at a line that starts a numbered section, so a clause is never cut, unless one section alone is too long.
const HEADING = /^\s*(?:\d+(?:\.\d+)*[.)]|section\s+\d|article\s+[\dIVX])/i

export function chunkContract(text: string, size = 12000): string[] {
  const parts: string[] = []
  let cur: string[] = []
  let len = 0
  for (const line of text.split('\n')) {
    const startsSection = HEADING.test(line)
    if (len > 0 && ((startsSection && len + line.length > size) || len + line.length > size * 2)) {
      parts.push(cur.join('\n'))
      cur = []
      len = 0
    }
    cur.push(line)
    len += line.length + 1
  }
  if (cur.join('').trim()) parts.push(cur.join('\n'))
  return parts
}

export function mergeAnalyses(rs: AnalyzeResponse[]): AnalyzeResponse {
  const clauses = rs.flatMap((r, k) => {
    const offset = rs.slice(0, k).reduce((n, x) => n + x.total_clauses, 0)
    return r.clauses.map((c) => ({ ...c, position: c.position + offset }))
  })
  const terms = rs.map((r) => r.key_terms).filter((t) => t !== undefined)
  const uniq = <T,>(xs: T[], key: (x: T) => string) => [...new Map(xs.map((x) => [key(x), x])).values()]
  return {
    total_clauses: clauses.length,
    flagged_count: rs.reduce((n, r) => n + r.flagged_count, 0),
    abstained_count: rs.reduce((n, r) => n + r.abstained_count, 0),
    clauses,
    key_terms: terms.length
      ? {
          ok: terms.some((t) => t.ok),
          backend: terms[0].backend,
          parties: uniq(terms.flatMap((t) => t.parties), (p) => p),
          dates: uniq(terms.flatMap((t) => t.dates), (d) => d.value),
          amounts: uniq(terms.flatMap((t) => t.amounts), (a) => a.value),
        }
      : undefined,
  }
}
