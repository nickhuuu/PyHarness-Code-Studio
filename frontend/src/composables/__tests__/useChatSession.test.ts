import { describe, expect, it } from 'vitest'
import { applyStreamEvent } from '@/composables/useChatSession'
import type { ChatMessageRecord } from '@/types/protocol'

function createBlankAssistant(): ChatMessageRecord {
  return {
    id: 'msg-1',
    role: 'assistant',
    content: '',
    thinking: '',
    thinking_ms: 0,
    tool_calls: [],
    subagents: [],
    pending_approvals: [],
    usage: null,
    created_at: new Date().toISOString(),
  }
}

describe('applyStreamEvent（流式事件状态机归约）', () => {
  it('能够拼接思考流、正文流、工具状态以及审批挂起', () => {
    const msg = createBlankAssistant()

    applyStreamEvent(msg, {
      type: 'run_start',
      session_id: 's-1',
      message_id: 'msg-1',
      execution_mode: 'approve_edits',
      thinking_effort: 'high',
      model: 'deepseek-chat',
      resolved_model: 'deepseek-reasoner',
      is_resume: false,
    })
    applyStreamEvent(msg, { type: 'thinking_delta', delta: '分析代码...' })
    applyStreamEvent(msg, {
      type: 'tool_call_start',
      tool_call_id: 'tc-1',
      tool_name: 'edit_file',
      args: { path: 'calculator.py' },
    })
    const res = applyStreamEvent(msg, {
      type: 'approval_required',
      approvals: [
        {
          tool_call_id: 'tc-1',
          tool_name: 'edit_file',
          args: { path: 'calculator.py' },
          reason: '需用户确认编辑',
          category: 'file_edit',
          diff_preview: '--- a/calculator.py\n+++ b/calculator.py\n-a\n+b',
          target_path: 'calculator.py',
          command: null,
          agent_path: [],
        },
      ],
    })

    expect(msg.resolved_model).toBe('deepseek-reasoner')
    expect(msg.thinking).toBe('分析代码...')
    expect(msg.tool_calls[0].status).toBe('awaiting_approval')
    expect(res.pendingApprovals).toHaveLength(1)
  })

  it('能够归约 Subagent 启动、嵌套内部事件与完成摘要', () => {
    const msg = createBlankAssistant()

    applyStreamEvent(msg, {
      type: 'subagent_start',
      tool_call_id: 'sub-1',
      agent_name: 'explorer',
      task: '调研目录结构',
    })
    applyStreamEvent(msg, {
      type: 'subagent_event',
      parent_call_id: 'sub-1',
      agent_name: 'explorer',
      kind: 'tool_call',
      tool_call_id: 'inner-1',
      tool_name: 'read_file',
      args: { path: 'calculator.py' },
    })
    applyStreamEvent(msg, {
      type: 'subagent_end',
      tool_call_id: 'sub-1',
      agent_name: 'explorer',
      summary: '已完成调研',
      duration_ms: 420,
    })

    expect(msg.subagents).toHaveLength(1)
    expect(msg.subagents[0].events).toHaveLength(1)
    expect(msg.subagents[0].status).toBe('completed')
    expect(msg.subagents[0].summary).toBe('已完成调研')
  })
})
