import type { StreamEvent } from '@/types/protocol'

/**
 * 增量式 SSE（Server-Sent Events）分块解析器。
 * 处理任意字节边界切分导致的半包文本，输出结构化 StreamEvent 列表。
 */
export class SseChunkParser {
  private buffer = ''

  /** 喂入一段 UTF-8 解码文本，返回已完整解析的事件数组。 */
  feed(chunk: string): StreamEvent[] {
    this.buffer += chunk.replace(/\r\n/g, '\n')
    const events: StreamEvent[] = []

    let sepIndex = this.buffer.indexOf('\n\n')
    while (sepIndex !== -1) {
      const rawBlock = this.buffer.slice(0, sepIndex)
      this.buffer = this.buffer.slice(sepIndex + 2)

      const parsed = this.parseBlock(rawBlock)
      if (parsed) {
        events.push(parsed)
      }
      sepIndex = this.buffer.indexOf('\n\n')
    }

    return events
  }

  /** 解析单个 SSE 事件块中的 data 行。 */
  private parseBlock(block: string): StreamEvent | null {
    const dataLines: string[] = []
    for (const line of block.split('\n')) {
      if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trimStart())
      }
    }
    if (dataLines.length === 0) return null

    const rawJson = dataLines.join('\n').trim()
    if (!rawJson) return null

    try {
      return JSON.parse(rawJson) as StreamEvent
    } catch {
      return null
    }
  }
}
