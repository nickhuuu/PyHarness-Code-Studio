import { describe, expect, it } from 'vitest'
import { parseDiffLines } from '@/utils/diffParser'
import { SseChunkParser } from '@/utils/sseParser'
import { renderMarkdown } from '@/utils/markdown'

describe('SseChunkParser（SSE 分块流式解析器）', () => {
  it('能够正确重组跨网络分片到达的 SSE 事件', () => {
    const parser = new SseChunkParser()
    const received: unknown[] = []

    // 模拟 JSON 与分隔符被截断在两个分片中的边界情况
    received.push(...parser.feed('event: text_delta\ndata: {"type":"text_del'))
    expect(received).toHaveLength(0)

    received.push(
      ...parser.feed(
        'ta","delta":"你好"}\n\nevent: run_end\ndata: {"type":"run_end","status":"completed"}\n\n',
      ),
    )

    expect(received).toHaveLength(2)
    expect(received[0]).toEqual({ type: 'text_delta', delta: '你好' })
    expect(received[1]).toEqual({ type: 'run_end', status: 'completed' })
  })
})

describe('parseDiffLines（Unified Diff 行级解析）', () => {
  it('能够准确区分文件头、Hunk、新增、删除与上下文行', () => {
    const diff = [
      '--- a/calc.py',
      '+++ b/calc.py',
      '@@ -1,2 +1,2 @@',
      ' def add(a, b):',
      '-    return a - b',
      '+    return a + b',
    ].join('\n')

    const lines = parseDiffLines(diff)
    expect(lines.map((l) => l.kind)).toEqual([
      'meta',
      'meta',
      'hunk',
      'context',
      'remove',
      'add',
    ])
    expect(lines[4].content).toBe('-    return a - b')
    expect(lines[5].content).toBe('+    return a + b')
  })
})

describe('renderMarkdown（Markdown 渲染与代码高亮）', () => {
  it('应渲染标题、行内代码与带高亮包裹的代码块', () => {
    const html = renderMarkdown('### 测试\n\n```python\ndef add(a, b):\n    return a + b\n```')
    expect(html).toContain('<h3')
    expect(html).toContain('hljs')
    expect(html).toContain('add')
  })
})
