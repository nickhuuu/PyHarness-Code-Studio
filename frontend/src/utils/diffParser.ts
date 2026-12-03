/**
 * Unified Diff 文本行级解析器：为前端审批卡片提供语义着色与行号渲染数据。
 */

export interface DiffLine {
  kind: 'meta' | 'hunk' | 'add' | 'remove' | 'context'
  content: string
  oldLine: number | null
  newLine: number | null
}

const HUNK_HEADER_RE = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/

export function parseDiffLines(diffText: string): DiffLine[] {
  const lines = diffText.replace(/\r\n/g, '\n').split('\n')
  const result: DiffLine[] = []
  let oldCursor = 0
  let newCursor = 0

  for (const raw of lines) {
    if (raw.startsWith('--- ') || raw.startsWith('+++ ')) {
      result.push({ kind: 'meta', content: raw, oldLine: null, newLine: null })
      continue
    }

    const hunkMatch = raw.match(HUNK_HEADER_RE)
    if (hunkMatch || raw.startsWith('@@')) {
      if (hunkMatch) {
        oldCursor = Number.parseInt(hunkMatch[1], 10)
        newCursor = Number.parseInt(hunkMatch[2], 10)
      }
      result.push({ kind: 'hunk', content: raw, oldLine: null, newLine: null })
      continue
    }

    if (raw.startsWith('+')) {
      result.push({ kind: 'add', content: raw, oldLine: null, newLine: newCursor || null })
      if (newCursor > 0) newCursor += 1
      continue
    }

    if (raw.startsWith('-')) {
      result.push({ kind: 'remove', content: raw, oldLine: oldCursor || null, newLine: null })
      if (oldCursor > 0) oldCursor += 1
      continue
    }

    // 跳过末尾纯空分割行
    if (raw === '' && result.length > 0 && result[result.length - 1].kind !== 'hunk') {
      continue
    }

    result.push({
      kind: 'context',
      content: raw,
      oldLine: oldCursor || null,
      newLine: newCursor || null,
    })
    if (oldCursor > 0) oldCursor += 1
    if (newCursor > 0) newCursor += 1
  }

  return result
}
