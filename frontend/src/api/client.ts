import type {
  ExecutionMode,
  GitFileChangeItem,
  GitFileDiffResponse,
  RevertChangeResponse,
  SessionDetail,
  SessionSummary,
  SettingsStatus,
  SkillDetail,
  SkillFileContent,
  SkillItem,
  SkillScope,
  StreamEvent,
  SubagentDescriptor,
  SubagentScope,
  ThinkingEffort,
  WorkspaceFileContent,
  WorkspaceNode,
} from '@/types/protocol'
import { demoApiClient } from '@/api/demoMock'
import { DEMO_MODE } from '@/utils/demo'
import { SseChunkParser } from '@/utils/sseParser'

const API_BASE = '/api'

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!response.ok) {
    let detail = `请求失败 (${response.status})`
    try {
      const data = (await response.json()) as { detail?: string }
      if (data?.detail) detail = data.detail
    } catch {
      // 忽略非 JSON 错误响应体
    }
    throw new Error(detail)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

async function streamPostEvents(
  url: string,
  body: Record<string, unknown>,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}${url}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })

  if (!response.ok || !response.body) {
    let detail = `流式请求失败 (${response.status})`
    try {
      const err = (await response.json()) as { detail?: string }
      if (err?.detail) detail = err.detail
    } catch {
      // 忽略非 JSON 体
    }
    throw new Error(detail)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  const parser = new SseChunkParser()

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      const text = decoder.decode(value, { stream: true })
      for (const evt of parser.feed(text)) {
        onEvent(evt)
      }
    }
    const tail = decoder.decode()
    if (tail) {
      for (const evt of parser.feed(tail)) {
        onEvent(evt)
      }
    }
  } finally {
    reader.releaseLock()
  }
}

const realApiClient = {
  // 系统与模型设置
  getSettings: () => requestJson<SettingsStatus>('/settings'),
  updateSettings: (payload: {
    deepseek_api_key?: string
    deepseek_base_url?: string
    default_model?: string
  }) =>
    requestJson<SettingsStatus>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // 演示工作区浏览、切换与重置
  getWorkspaceTree: () => requestJson<WorkspaceNode[]>('/workspace/tree'),
  getWorkspaceFile: (path: string) =>
    requestJson<WorkspaceFileContent>(`/workspace/file?path=${encodeURIComponent(path)}`),
  switchWorkspace: (payload: { preset_id?: string; custom_path?: string }) =>
    requestJson<SettingsStatus>('/workspace/switch', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  resetWorkspace: () =>
    requestJson<WorkspaceNode[]>('/workspace/reset', {
      method: 'POST',
    }),
  listWorkspaceChanges: () => requestJson<GitFileChangeItem[]>('/workspace/changes'),
  getWorkspaceChangeDiff: (path: string) =>
    requestJson<GitFileDiffResponse>(`/workspace/changes/diff?path=${encodeURIComponent(path)}`),
  revertWorkspaceChanges: (payload: { path?: string; scope: 'file' | 'agent_only' }) =>
    requestJson<RevertChangeResponse>('/workspace/changes/revert', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // 多文件 Skills 技能包管理
  listSkills: () => requestJson<SkillItem[]>('/skills'),
  getSkill: (scope: SkillScope, slug: string) =>
    requestJson<SkillDetail>(`/skills/${scope}/${encodeURIComponent(slug)}`),
  createSkill: (
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ) =>
    requestJson<SkillDetail>(`/skills/${scope}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateSkill: (scope: SkillScope, slug: string, raw_content: string) =>
    requestJson<SkillDetail>(`/skills/${scope}/${encodeURIComponent(slug)}`, {
      method: 'PUT',
      body: JSON.stringify({ raw_content }),
    }),
  deleteSkill: (scope: SkillScope, slug: string) =>
    requestJson<void>(`/skills/${scope}/${encodeURIComponent(slug)}`, {
      method: 'DELETE',
    }),
  readSkillFile: (scope: SkillScope, slug: string, path: string) =>
    requestJson<SkillFileContent>(
      `/skills/${scope}/${encodeURIComponent(slug)}/files?path=${encodeURIComponent(path)}`,
    ),
  saveSkillFile: (scope: SkillScope, slug: string, relative_path: string, content: string) =>
    requestJson<SkillFileContent>(`/skills/${scope}/${encodeURIComponent(slug)}/files`, {
      method: 'PUT',
      body: JSON.stringify({ relative_path, content }),
    }),
  deleteSkillFile: (scope: SkillScope, slug: string, path: string) =>
    requestJson<void>(
      `/skills/${scope}/${encodeURIComponent(slug)}/files?path=${encodeURIComponent(path)}`,
      { method: 'DELETE' },
    ),

  // 可配置 Subagents 管理
  listSubagents: () => requestJson<SubagentDescriptor[]>('/subagents'),
  createSubagent: (
    scope: 'global' | 'workspace',
    payload: {
      name: string
      title: string
      role: string
      description: string
      readonly: boolean
      enabled: boolean
      instructions: string
    },
  ) =>
    requestJson<SubagentDescriptor>(`/subagents/${scope}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateSubagent: (
    scope: SubagentScope,
    name: string,
    payload: {
      title?: string
      role?: string
      description?: string
      readonly?: boolean
      enabled?: boolean
      instructions?: string
    },
  ) =>
    requestJson<SubagentDescriptor>(`/subagents/${scope}/${encodeURIComponent(name)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteSubagent: (scope: 'global' | 'workspace', name: string) =>
    requestJson<void>(`/subagents/${scope}/${encodeURIComponent(name)}`, {
      method: 'DELETE',
    }),

  // 会话管理与流式对话
  listSessions: () => requestJson<SessionSummary[]>('/sessions'),
  createSession: (payload: {
    title?: string
    execution_mode: ExecutionMode
    thinking_effort: ThinkingEffort
    model?: string
  }) =>
    requestJson<SessionDetail>('/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getSession: (sessionId: string) => requestJson<SessionDetail>(`/sessions/${sessionId}`),
  updateSession: (
    sessionId: string,
    payload: {
      title?: string
      execution_mode?: ExecutionMode
      thinking_effort?: ThinkingEffort
      model?: string
    },
  ) =>
    requestJson<SessionDetail>(`/sessions/${sessionId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteSession: (sessionId: string) =>
    requestJson<void>(`/sessions/${sessionId}`, { method: 'DELETE' }),

  streamMessage: (
    sessionId: string,
    payload: {
      content: string
      execution_mode: ExecutionMode
      thinking_effort: ThinkingEffort
      model: string
    },
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ) => streamPostEvents(`/sessions/${sessionId}/messages`, payload, onEvent, signal),

  streamApproval: (
    sessionId: string,
    decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>,
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ) => streamPostEvents(`/sessions/${sessionId}/approve`, { decisions }, onEvent, signal),
}

// 预览模式（GitHub Pages 静态演示）彻底拦截全部后端请求，返回内存 Mock 数据与模拟流
export const apiClient: typeof realApiClient = DEMO_MODE ? demoApiClient : realApiClient
