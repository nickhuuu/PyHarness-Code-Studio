/**
 * 前后端通信协议类型定义（与 backend/app/schemas.py 严格对齐）。
 */

export type ExecutionMode = 'approve_edits' | 'full_auto'
export type ThinkingEffort = 'off' | 'low' | 'medium' | 'high'
export type SkillScope = 'global' | 'workspace'
export type SubagentScope = 'global' | 'workspace' | 'builtin'

export interface SubagentDescriptor {
  name: string
  title: string
  description: string
  role: string
  readonly: boolean
  enabled: boolean
  scope: SubagentScope
  instructions: string
  file_path: string | null
  overridden_by_workspace: boolean
}

export interface WorkspacePreset {
  id: string
  name: string
  path: string
  description: string
  resettable: boolean
  active: boolean
}

export interface SettingsStatus {
  api_key_configured: boolean
  api_key_masked: string
  base_url: string
  default_model: string
  available_models: string[]
  workspace_dir: string
  workspace_name: string
  workspace_resettable: boolean
  workspace_presets: WorkspacePreset[]
  global_skills_dir: string
  workspace_skills_dir: string
  subagents: SubagentDescriptor[]
}

export interface PendingApprovalItem {
  tool_call_id: string
  tool_name: string
  args: Record<string, unknown>
  reason: string
  category: 'file_edit' | 'file_write' | 'shell' | 'other'
  diff_preview: string | null
  target_path: string | null
  command: string | null
  agent_path: string[]
}

export interface ToolCallRecord {
  tool_call_id: string
  tool_name: string
  args: Record<string, unknown>
  status: 'running' | 'completed' | 'awaiting_approval' | 'approved' | 'denied'
  output: string
  duration_ms: number
  decision_message?: string | null
}

export interface SubagentNestedEvent {
  type: 'subagent_event'
  parent_call_id: string
  agent_name: string
  kind: 'thinking' | 'text' | 'tool_call' | 'tool_result'
  content?: string
  tool_call_id?: string
  tool_name?: string
  args?: Record<string, unknown>
  output?: string
}

export interface SubagentRunRecord {
  tool_call_id: string
  agent_name: string
  task: string
  status: 'running' | 'completed'
  events: SubagentNestedEvent[]
  summary: string
  duration_ms: number
}

export interface UsageInfo {
  requests: number
  input_tokens: number
  output_tokens: number
  total_tokens: number
}

export interface ChatMessageRecord {
  id: string
  role: 'user' | 'assistant'
  content: string
  thinking: string
  thinking_ms: number
  resolved_model?: string | null
  execution_mode?: ExecutionMode | null
  thinking_effort?: ThinkingEffort | null
  tool_calls: ToolCallRecord[]
  subagents: SubagentRunRecord[]
  pending_approvals: PendingApprovalItem[]
  usage: UsageInfo | null
  created_at: string
}

export interface SessionSummary {
  id: string
  title: string
  execution_mode: ExecutionMode
  thinking_effort: ThinkingEffort
  model: string
  has_pending_approval: boolean
  message_count: number
  created_at: string
  updated_at: string
}

export interface SessionDetail extends SessionSummary {
  messages: ChatMessageRecord[]
  pending_approvals: PendingApprovalItem[]
}

export interface SkillItem {
  slug: string
  name: string
  description: string
  scope: SkillScope
  file_path: string
  relative_path: string
  overridden_by_workspace: boolean
  preview: string
  extra_files_count: number
  updated_at: string
}

export interface SkillDetail extends SkillItem {
  raw_content: string
  body: string
  frontmatter: Record<string, unknown>
  extra_files: string[]
}

export interface SkillFileContent {
  relative_path: string
  content: string
  language: string
  size: number
}

export interface WorkspaceNode {
  name: string
  path: string
  kind: 'file' | 'directory'
  size: number | null
  children: WorkspaceNode[]
}

export interface WorkspaceFileContent {
  path: string
  name: string
  content: string
  size: number
  language: string
}

export interface GitFileChangeItem {
  path: string
  status: 'modified' | 'added' | 'deleted' | 'untracked'
  additions: number
  deletions: number
  agent_modified: boolean
  had_user_edits_before_agent: boolean
  safe_to_revert: boolean
}

export interface GitFileDiffResponse {
  path: string
  status: 'modified' | 'added' | 'deleted' | 'untracked'
  diff: string
  agent_modified: boolean
  had_user_edits_before_agent: boolean
  safe_to_revert: boolean
}

export interface RevertChangeResponse {
  reverted_files: string[]
  remaining_changes: GitFileChangeItem[]
}

export type StreamEvent =
  | {
      type: 'run_start'
      session_id: string
      message_id: string
      execution_mode: ExecutionMode
      thinking_effort: ThinkingEffort
      model: string
      resolved_model?: string
      is_resume: boolean
    }
  | { type: 'thinking_delta'; delta: string }
  | { type: 'text_delta'; delta: string }
  | {
      type: 'tool_call_start'
      tool_call_id: string
      tool_name: string
      args: Record<string, unknown>
    }
  | { type: 'tool_call_delta'; tool_call_id: string; args_delta: string }
  | {
      type: 'tool_result'
      tool_call_id: string
      tool_name: string
      output: string
      duration_ms: number
    }
  | { type: 'subagent_start'; tool_call_id: string; agent_name: string; task: string }
  | SubagentNestedEvent
  | {
      type: 'subagent_end'
      tool_call_id: string
      agent_name: string
      summary: string
      duration_ms: number
    }
  | { type: 'approval_required'; approvals: PendingApprovalItem[] }
  | { type: 'session_title_updated'; session_id: string; title: string }
  | { type: 'usage_update'; usage: UsageInfo }
  | {
      type: 'run_end'
      status: 'completed' | 'awaiting_approval'
      session_id: string
      message_id: string
    }
  | { type: 'error'; message: string }
