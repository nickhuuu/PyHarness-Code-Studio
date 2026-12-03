import { computed, ref } from 'vue'
import { apiClient } from '@/api/client'
import type {
  ChatMessageRecord,
  ExecutionMode,
  PendingApprovalItem,
  SessionDetail,
  SessionSummary,
  StreamEvent,
  ThinkingEffort,
} from '@/types/protocol'

/**
 * 纯函数状态归约器：将单条 SSE 流式事件应用到目标助手消息上。
 * 抽离为纯函数以便通过 Vitest 独立执行 TDD 单元测试。
 */
export function applyStreamEvent(
  assistant: ChatMessageRecord,
  event: StreamEvent,
): {
  pendingApprovals?: PendingApprovalItem[]
  error?: string
  finished?: boolean
  shouldRefreshWorkspace?: boolean
} {
  switch (event.type) {
    case 'run_start':
      if (event.resolved_model) {
        assistant.resolved_model = event.resolved_model
      }
      assistant.execution_mode = event.execution_mode
      assistant.thinking_effort = event.thinking_effort
      return {}

    case 'thinking_delta':
      assistant.thinking += event.delta
      return {}

    case 'text_delta':
      assistant.content += event.delta
      return {}

    case 'tool_call_start': {
      const existing = assistant.tool_calls.find((t) => t.tool_call_id === event.tool_call_id)
      if (existing) {
        existing.args = event.args
        existing.status = 'running'
      } else {
        assistant.tool_calls.push({
          tool_call_id: event.tool_call_id,
          tool_name: event.tool_name,
          args: event.args,
          status: 'running',
          output: '',
          duration_ms: 0,
        })
      }
      return {}
    }

    case 'tool_result': {
      const target = assistant.tool_calls.find((t) => t.tool_call_id === event.tool_call_id)
      if (target) {
        if (target.status !== 'denied') {
          target.status = 'completed'
        }
        target.output = event.output
        target.duration_ms = event.duration_ms
      }
      const isMutationTool = ['edit_file', 'write_file', 'create_directory', 'run_command'].includes(
        event.tool_name,
      )
      return { shouldRefreshWorkspace: isMutationTool }
    }

    case 'subagent_start': {
      const existing = assistant.subagents.find((s) => s.tool_call_id === event.tool_call_id)
      if (!existing) {
        assistant.subagents.push({
          tool_call_id: event.tool_call_id,
          agent_name: event.agent_name,
          task: event.task,
          status: 'running',
          events: [],
          summary: '',
          duration_ms: 0,
        })
      }
      return {}
    }

    case 'subagent_event': {
      const target = assistant.subagents.find((s) => s.tool_call_id === event.parent_call_id)
      if (target) {
        const last = target.events[target.events.length - 1]
        if (
          (event.kind === 'thinking' || event.kind === 'text') &&
          last &&
          last.kind === event.kind
        ) {
          last.content = `${last.content ?? ''}${event.content ?? ''}`
        } else {
          target.events.push({ ...event })
        }
      }
      return {}
    }

    case 'subagent_end': {
      const target = assistant.subagents.find((s) => s.tool_call_id === event.tool_call_id)
      if (target) {
        target.status = 'completed'
        target.summary = event.summary
        target.duration_ms = event.duration_ms
      }
      return {}
    }

    case 'approval_required': {
      assistant.pending_approvals = event.approvals
      for (const approval of event.approvals) {
        const tc = assistant.tool_calls.find((t) => t.tool_call_id === approval.tool_call_id)
        if (tc) {
          tc.status = 'awaiting_approval'
        }
      }
      return { pendingApprovals: event.approvals }
    }

    case 'usage_update':
      assistant.usage = event.usage
      return {}

    case 'run_end':
      return { finished: true }

    case 'error':
      return { error: event.message, finished: true }

    default:
      return {}
  }
}

/**
 * 会话与流式对话核心组合式函数。
 */
export function useChatSession(onWorkspaceMutated?: () => void) {
  const sessions = ref<SessionSummary[]>([])
  const activeSession = ref<SessionDetail | null>(null)
  const isStreaming = ref(false)
  const streamError = ref<string | null>(null)
  const abortController = ref<AbortController | null>(null)

  const pendingApprovals = computed(() => activeSession.value?.pending_approvals ?? [])

  async function loadSessions(defaultModel: string) {
    sessions.value = await apiClient.listSessions()
    if (sessions.value.length > 0) {
      await selectSession(sessions.value[0].id)
    } else {
      await createNewSession(defaultModel)
    }
  }

  async function selectSession(sessionId: string) {
    streamError.value = null
    activeSession.value = await apiClient.getSession(sessionId)
  }

  async function createNewSession(
    defaultModel: string,
    executionMode: ExecutionMode = 'approve_edits',
    thinkingEffort: ThinkingEffort = 'medium',
  ) {
    streamError.value = null
    const created = await apiClient.createSession({
      execution_mode: executionMode,
      thinking_effort: thinkingEffort,
      model: defaultModel,
    })
    activeSession.value = created
    sessions.value = await apiClient.listSessions()
    return created
  }

  async function deleteSession(sessionId: string, defaultModel: string) {
    await apiClient.deleteSession(sessionId)
    sessions.value = await apiClient.listSessions()
    if (activeSession.value?.id === sessionId) {
      if (sessions.value.length > 0) {
        await selectSession(sessions.value[0].id)
      } else {
        await createNewSession(defaultModel)
      }
    }
  }

  async function updateSessionConfig(patch: {
    execution_mode?: ExecutionMode
    thinking_effort?: ThinkingEffort
    model?: string
  }) {
    if (!activeSession.value) return
    const updated = await apiClient.updateSession(activeSession.value.id, patch)
    activeSession.value = updated
    sessions.value = await apiClient.listSessions()
  }

  function stopStreaming() {
    abortController.value?.abort()
    abortController.value = null
    isStreaming.value = false
  }

  async function sendMessage(content: string) {
    if (!activeSession.value || !content.trim() || isStreaming.value) return
    const session = activeSession.value
    streamError.value = null

    const now = new Date().toISOString()
    session.messages.push({
      id: `local-user-${Date.now()}`,
      role: 'user',
      content: content.trim(),
      thinking: '',
      thinking_ms: 0,
      tool_calls: [],
      subagents: [],
      pending_approvals: [],
      usage: null,
      created_at: now,
    })

    const assistantMsg: ChatMessageRecord = {
      id: `local-asst-${Date.now()}`,
      role: 'assistant',
      content: '',
      thinking: '',
      thinking_ms: 0,
      tool_calls: [],
      subagents: [],
      pending_approvals: [],
      usage: null,
      created_at: now,
    }
    session.messages.push(assistantMsg)
    const reactiveAssistant = session.messages[session.messages.length - 1]

    isStreaming.value = true
    const controller = new AbortController()
    abortController.value = controller
    const thinkingStart = ref<number | null>(null)

    try {
      await apiClient.streamMessage(
        session.id,
        {
          content: content.trim(),
          execution_mode: session.execution_mode,
          thinking_effort: session.thinking_effort,
          model: session.model,
        },
        (evt) => {
          if (evt.type === 'thinking_delta' && thinkingStart.value === null) {
            thinkingStart.value = performance.now()
          }
          if (evt.type === 'text_delta' && thinkingStart.value !== null) {
            reactiveAssistant.thinking_ms += Math.round(performance.now() - thinkingStart.value)
            thinkingStart.value = null
          }
          if (evt.type === 'session_title_updated') {
            session.title = evt.title
            const item = sessions.value.find((s) => s.id === evt.session_id)
            if (item) item.title = evt.title
          }
          const outcome = applyStreamEvent(reactiveAssistant, evt)
          if (outcome.pendingApprovals) {
            session.pending_approvals = outcome.pendingApprovals
            session.has_pending_approval = outcome.pendingApprovals.length > 0
          }
          if (outcome.error) {
            streamError.value = outcome.error
          }
          if (outcome.shouldRefreshWorkspace) {
            onWorkspaceMutated?.()
          }
        },
        controller.signal,
      )
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        streamError.value = (err as Error).message || '请求发送失败'
      }
    } finally {
      if (thinkingStart.value !== null) {
        reactiveAssistant.thinking_ms += Math.round(performance.now() - thinkingStart.value)
      }
      isStreaming.value = false
      abortController.value = null
      try {
        activeSession.value = await apiClient.getSession(session.id)
        sessions.value = await apiClient.listSessions()
        onWorkspaceMutated?.()
      } catch {
        // 忽略尾部刷新异常
      }
    }
  }

  async function submitApprovals(
    decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>,
  ) {
    if (!activeSession.value || isStreaming.value) return
    const session = activeSession.value
    streamError.value = null

    // 先在本地更新审批状态，提供零延迟交互反馈
    session.pending_approvals = []
    session.has_pending_approval = false
    const lastMsg = session.messages[session.messages.length - 1]
    if (!lastMsg || lastMsg.role !== 'assistant') return
    lastMsg.pending_approvals = []
    for (const dec of decisions) {
      const tc = lastMsg.tool_calls.find((t) => t.tool_call_id === dec.tool_call_id)
      if (tc) {
        tc.status = dec.approved ? 'approved' : 'denied'
        tc.decision_message = dec.message ?? null
      }
    }

    isStreaming.value = true
    const controller = new AbortController()
    abortController.value = controller

    try {
      await apiClient.streamApproval(
        session.id,
        decisions,
        (evt) => {
          const outcome = applyStreamEvent(lastMsg, evt)
          if (outcome.pendingApprovals) {
            session.pending_approvals = outcome.pendingApprovals
            session.has_pending_approval = outcome.pendingApprovals.length > 0
          }
          if (outcome.error) {
            streamError.value = outcome.error
          }
          if (outcome.shouldRefreshWorkspace) {
            onWorkspaceMutated?.()
          }
        },
        controller.signal,
      )
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        streamError.value = (err as Error).message || '审批恢复失败'
      }
    } finally {
      isStreaming.value = false
      abortController.value = null
      try {
        activeSession.value = await apiClient.getSession(session.id)
        sessions.value = await apiClient.listSessions()
        onWorkspaceMutated?.()
      } catch {
        // 忽略尾部刷新异常
      }
    }
  }

  return {
    sessions,
    activeSession,
    isStreaming,
    streamError,
    pendingApprovals,
    loadSessions,
    selectSession,
    createNewSession,
    deleteSession,
    updateSessionConfig,
    sendMessage,
    submitApprovals,
    stopStreaming,
  }
}
