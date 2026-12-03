<script setup lang="ts">
import { ref } from 'vue'
import {
  BookMarked,
  Bot,
  FolderInput,
  FolderTree,
  GitBranch,
  Lock,
  MessageSquare,
  Plus,
  RefreshCw,
  RotateCcw,
  Send,
  Settings2,
  ShieldAlert,
  Trash2,
} from 'lucide-vue-next'
import orionLogo from '@/assets/oclogo_dark.svg'
import WorkspaceTreeNode from '@/components/WorkspaceTreeNode.vue'
import type {
  GitFileChangeItem,
  SessionSummary,
  SubagentDescriptor,
  WorkspaceNode,
  WorkspacePreset,
} from '@/types/protocol'

/**
 * 左侧极客工作台导航栏：
 * - 顶部品牌与对话/Skills 视图切换
 * - 历史会话列表
 * - 下半区三标签切换：「工作区（含状态一致性锁与重置）」「变更（Git 变更总览与安全回滚）」「Subagents」
 */
defineProps<{
  activeView: 'chat' | 'skills'
  sessions: SessionSummary[]
  activeSessionId: string | null
  workspaceTree: WorkspaceNode[]
  workspaceName: string
  workspaceDir: string
  workspacePresets: WorkspacePreset[]
  workspaceResettable: boolean
  workspaceLocked: boolean
  gitChanges: GitFileChangeItem[]
  agentModifiedCount: number
  subagents: SubagentDescriptor[]
  skillCount: number
  busyWorkspace?: boolean
  reverting?: boolean
}>()

const emit = defineEmits<{
  'update:activeView': [view: 'chat' | 'skills']
  createSession: []
  selectSession: [id: string]
  deleteSession: [id: string]
  openFile: [path: string]
  refreshTree: []
  switchWorkspacePreset: [presetId: string]
  switchWorkspaceCustom: [customPath: string]
  resetWorkspace: []
  refreshChanges: []
  openChangeDiff: [path: string]
  revertSingleChange: [path: string]
  revertAllAgentChanges: []
  delegateSubagent: [agentName: string]
  editSubagent: [agent: SubagentDescriptor]
  createSubagent: []
}>()

const lowerTab = ref<'files' | 'changes' | 'subagents'>('files')
const showCustomPathInput = ref(false)
const customPathDraft = ref('')

function handleCustomPathSubmit() {
  if (!customPathDraft.value.trim()) return
  emit('switchWorkspaceCustom', customPathDraft.value.trim())
  showCustomPathInput.value = false
  customPathDraft.value = ''
}

function statusLabel(status: GitFileChangeItem['status']) {
  const map: Record<GitFileChangeItem['status'], string> = {
    modified: 'M',
    added: 'A',
    deleted: 'D',
    untracked: 'U',
  }
  return map[status]
}
</script>

<template>
  <aside
    class="glass-panel flex h-full w-76 shrink-0 flex-col border-r border-violet-500/20 bg-[#080b18]/90"
  >
    <!-- 品牌抬头 -->
    <div class="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
      <div class="flex items-center gap-2.5">
        <img
          :src="orionLogo"
          alt="ORION Logo"
          class="h-9 w-9 shrink-0 object-contain drop-shadow-[0_0_12px_rgba(168,85,247,0.45)]"
        />
        <div>
          <div class="text-aurora text-sm font-bold tracking-wide">ORION CODER</div>
          <div class="text-[10px] tracking-wider text-slate-400 uppercase">Pydantic AI Studio</div>
        </div>
      </div>

      <button
        type="button"
        title="新建会话"
        class="flex h-8 w-8 items-center justify-center rounded-lg border border-violet-500/30 bg-violet-500/15 text-violet-200 transition hover:border-cyan-400/60 hover:bg-cyan-500/20 hover:text-cyan-200"
        @click="emit('createSession')"
      >
        <Plus class="h-4 w-4" />
      </button>
    </div>

    <!-- 主视图导航：对话工作台 vs Skills 管理 -->
    <div class="grid grid-cols-2 gap-1.5 border-b border-slate-800/80 p-2.5">
      <button
        type="button"
        class="flex items-center justify-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-medium transition"
        :class="
          activeView === 'chat'
            ? 'bg-gradient-to-r from-cyan-500/25 via-violet-500/25 to-fuchsia-500/25 text-white shadow-[0_0_0_1px_rgba(168,85,247,0.45)_inset]'
            : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
        "
        @click="emit('update:activeView', 'chat')"
      >
        <MessageSquare class="h-3.5 w-3.5 text-cyan-300" />
        对话工作台
      </button>

      <button
        type="button"
        class="flex items-center justify-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-medium transition"
        :class="
          activeView === 'skills'
            ? 'bg-gradient-to-r from-cyan-500/25 via-violet-500/25 to-fuchsia-500/25 text-white shadow-[0_0_0_1px_rgba(168,85,247,0.45)_inset]'
            : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
        "
        @click="emit('update:activeView', 'skills')"
      >
        <BookMarked class="h-3.5 w-3.5 text-fuchsia-300" />
        Skills
        <span class="rounded-full bg-fuchsia-500/20 px-1.5 py-0.2 text-[10px] text-fuchsia-200">
          {{ skillCount }}
        </span>
      </button>
    </div>

    <!-- 会话列表区 -->
    <div class="flex max-h-[26%] flex-col border-b border-slate-800/80 px-2.5 py-2">
      <div class="mb-1.5 flex items-center justify-between px-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
        <span>历史会话</span>
        <span>{{ sessions.length }}</span>
      </div>

      <div class="space-y-1 overflow-y-auto pr-1">
        <div
          v-for="sess in sessions"
          :key="sess.id"
          class="group flex cursor-pointer items-center justify-between rounded-xl px-2.5 py-1.5 text-xs transition"
          :class="
            sess.id === activeSessionId
              ? 'border border-cyan-500/35 bg-gradient-to-r from-cyan-500/15 to-violet-500/15 text-slate-100'
              : 'border border-transparent text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
          "
          @click="
            () => {
              emit('selectSession', sess.id)
              emit('update:activeView', 'chat')
            }
          "
        >
          <div class="flex min-w-0 items-center gap-2">
            <ShieldAlert
              v-if="sess.has_pending_approval"
              class="h-3.5 w-3.5 shrink-0 animate-pulse text-amber-400"
              title="有待审批工具调用"
            />
            <span class="truncate font-medium">{{ sess.title }}</span>
          </div>

          <button
            type="button"
            title="删除会话"
            class="opacity-0 transition group-hover:opacity-100 hover:text-rose-400"
            @click.stop="emit('deleteSession', sess.id)"
          >
            <Trash2 class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>

    <!-- 下半部分：工作区 / Git 变更总览 / Subagents 三标签 -->
    <div class="flex min-h-0 flex-1 flex-col px-2.5 py-2.5">
      <div class="mb-2 flex items-center gap-1 rounded-lg bg-slate-900/90 p-1">
        <button
          type="button"
          class="flex flex-1 items-center justify-center gap-1 rounded-md py-1 text-[11px] font-medium transition"
          :class="
            lowerTab === 'files'
              ? 'bg-violet-500/25 text-cyan-200'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="lowerTab = 'files'"
        >
          <FolderTree class="h-3 w-3" />
          工作区
        </button>

        <button
          type="button"
          class="flex flex-1 items-center justify-center gap-1 rounded-md py-1 text-[11px] font-medium transition"
          :class="
            lowerTab === 'changes'
              ? 'bg-amber-500/25 text-amber-200'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="
            () => {
              lowerTab = 'changes'
              emit('refreshChanges')
            }
          "
        >
          <GitBranch class="h-3 w-3" />
          变更
          <span
            v-if="gitChanges.length > 0"
            class="rounded-full bg-amber-500/30 px-1.5 text-[9px] text-amber-100"
          >
            {{ gitChanges.length }}
          </span>
        </button>

        <button
          type="button"
          class="flex flex-1 items-center justify-center gap-1 rounded-md py-1 text-[11px] font-medium transition"
          :class="
            lowerTab === 'subagents'
              ? 'bg-fuchsia-500/25 text-fuchsia-200'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="lowerTab = 'subagents'"
        >
          <Bot class="h-3 w-3" />
          Subagents
        </button>
      </div>

      <!-- 标签 1：工作区切换器 + 文件树 -->
      <template v-if="lowerTab === 'files'">
        <div class="mb-2 space-y-1.5 rounded-xl border border-slate-800/90 bg-slate-950/65 p-2">
          <div class="flex items-center gap-1">
            <select
              :disabled="busyWorkspace || workspaceLocked"
              :value="workspacePresets.find((p) => p.active)?.id ?? '__custom__'"
              :title="
                workspaceLocked
                  ? '存在执行中任务或待审批工具调用，已锁定工作区切换以保证状态一致'
                  : '切换演示工作区'
              "
              class="font-mono-code min-w-0 flex-1 rounded-lg border border-slate-700/80 bg-slate-900 px-2 py-1 text-[11px] text-cyan-200 outline-none focus:border-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
              @change="
                ($event.target as HTMLSelectElement).value !== '__custom__' &&
                  emit('switchWorkspacePreset', ($event.target as HTMLSelectElement).value)
              "
            >
              <option
                v-for="preset in workspacePresets"
                :key="preset.id"
                :value="preset.id"
                class="bg-slate-950 text-slate-100"
              >
                {{ preset.name }}
              </option>
              <option
                v-if="!workspacePresets.some((p) => p.active)"
                value="__custom__"
                class="bg-slate-950 text-amber-200"
              >
                自定义：{{ workspaceName }}
              </option>
            </select>

            <button
              type="button"
              :disabled="workspaceLocked"
              title="切换到自定义本地目录"
              class="rounded-lg border border-slate-700/80 bg-slate-900 p-1 text-slate-300 transition hover:border-cyan-400/60 hover:text-cyan-200 disabled:cursor-not-allowed disabled:opacity-40"
              @click="showCustomPathInput = !showCustomPathInput"
            >
              <FolderInput class="h-3.5 w-3.5" />
            </button>

            <button
              v-if="workspaceResettable"
              type="button"
              :disabled="busyWorkspace || workspaceLocked"
              title="一键重置当前演示目录到初始状态"
              class="rounded-lg border border-amber-500/35 bg-amber-500/10 p-1 text-amber-300 transition hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-40"
              @click="emit('resetWorkspace')"
            >
              <RotateCcw class="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              title="刷新文件树"
              class="rounded-lg border border-slate-700/80 bg-slate-900 p-1 text-slate-400 transition hover:text-cyan-300"
              @click="emit('refreshTree')"
            >
              <RefreshCw class="h-3 w-3" />
            </button>
          </div>

          <div
            v-if="workspaceLocked"
            class="flex items-center gap-1 rounded-md bg-amber-500/15 px-2 py-1 text-[10px] text-amber-200"
          >
            <Lock class="h-3 w-3 shrink-0" />
            <span>任务执行或待审批中，已锁定工作区切换</span>
          </div>

          <div v-if="showCustomPathInput && !workspaceLocked" class="flex items-center gap-1">
            <input
              v-model="customPathDraft"
              type="text"
              placeholder="输入本地目录路径…"
              class="font-mono-code min-w-0 flex-1 rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-100 outline-none focus:border-cyan-400"
              @keydown.enter.prevent="handleCustomPathSubmit"
            />
            <button
              type="button"
              class="rounded-md bg-cyan-500/25 px-2 py-1 text-[10px] font-medium text-cyan-200 hover:bg-cyan-500/40"
              @click="handleCustomPathSubmit"
            >
              切换
            </button>
          </div>

          <div class="font-mono-code truncate text-[10px] text-slate-500" :title="workspaceDir">
            {{ workspaceDir }}
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-y-auto pr-1">
          <WorkspaceTreeNode
            v-for="node in workspaceTree"
            :key="node.path"
            :node="node"
            @open-file="emit('openFile', $event)"
          />
          <div v-if="workspaceTree.length === 0" class="px-2 py-4 text-center text-xs text-slate-500">
            演示目录为空
          </div>
        </div>
      </template>

      <!-- 标签 2：Git 变更总览与安全回滚 -->
      <template v-else-if="lowerTab === 'changes'">
        <div class="mb-2 flex items-center justify-between gap-1.5 rounded-xl border border-amber-500/25 bg-amber-950/20 px-2.5 py-2">
          <div class="text-[11px] text-amber-100">
            <span>共 {{ gitChanges.length }} 处变更</span>
            <span v-if="agentModifiedCount > 0" class="ml-1 text-cyan-300">
              （Agent {{ agentModifiedCount }}）
            </span>
          </div>
          <div class="flex items-center gap-1">
            <button
              type="button"
              :disabled="agentModifiedCount === 0 || reverting || workspaceLocked"
              title="安全回滚本次 Agent 修改的所有文件（自动保留您原有的未提交修改）"
              class="flex items-center gap-1 rounded-md border border-amber-400/45 bg-amber-500/20 px-2 py-1 text-[10px] font-medium text-amber-200 transition hover:bg-amber-500/35 disabled:cursor-not-allowed disabled:opacity-40"
              @click="emit('revertAllAgentChanges')"
            >
              <RotateCcw class="h-3 w-3" />
              回滚 Agent
            </button>
            <button
              type="button"
              title="刷新 Git 状态"
              class="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-cyan-300"
              @click="emit('refreshChanges')"
            >
              <RefreshCw class="h-3 w-3" />
            </button>
          </div>
        </div>

        <div class="min-h-0 flex-1 space-y-1.5 overflow-y-auto pr-1">
          <div
            v-for="item in gitChanges"
            :key="item.path"
            class="rounded-xl border border-slate-800/90 bg-slate-950/75 p-2 transition hover:border-cyan-500/40"
          >
            <div class="flex items-center justify-between gap-1.5">
              <button
                type="button"
                class="font-mono-code flex min-w-0 flex-1 items-center gap-1.5 text-left text-[11px] text-slate-200 hover:text-cyan-200"
                @click="emit('openChangeDiff', item.path)"
              >
                <span
                  class="flex h-4 w-4 shrink-0 items-center justify-center rounded text-[9px] font-bold"
                  :class="
                    item.status === 'untracked' || item.status === 'added'
                      ? 'bg-emerald-500/25 text-emerald-300'
                      : item.status === 'deleted'
                        ? 'bg-rose-500/25 text-rose-300'
                        : 'bg-amber-500/25 text-amber-300'
                  "
                >
                  {{ statusLabel(item.status) }}
                </span>
                <span class="truncate" :title="item.path">{{ item.path }}</span>
              </button>

              <span class="font-mono-code shrink-0 text-[10px]">
                <span class="text-emerald-400">+{{ item.additions }}</span>
                <span class="ml-1 text-rose-400">-{{ item.deletions }}</span>
              </span>
            </div>

            <div class="mt-1.5 flex items-center justify-between gap-1">
              <span
                class="rounded px-1.5 py-0.5 text-[9px]"
                :class="
                  item.agent_modified
                    ? 'bg-cyan-500/15 text-cyan-300'
                    : 'bg-slate-800 text-slate-400'
                "
              >
                {{
                  item.agent_modified
                    ? item.had_user_edits_before_agent
                      ? 'Agent修改 · 保留原改'
                      : 'Agent 修改'
                    : '本地未提交 · 受保护'
                }}
              </span>

              <div class="flex items-center gap-1">
                <button
                  type="button"
                  class="rounded bg-slate-800/80 px-1.5 py-0.5 text-[10px] text-cyan-200 hover:bg-cyan-500/20"
                  @click="emit('openChangeDiff', item.path)"
                >
                  Diff
                </button>
                <button
                  v-if="item.safe_to_revert"
                  type="button"
                  :disabled="reverting || workspaceLocked"
                  class="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-200 hover:bg-amber-500/30 disabled:opacity-40"
                  @click="emit('revertSingleChange', item.path)"
                >
                  回滚
                </button>
              </div>
            </div>
          </div>

          <div
            v-if="gitChanges.length === 0"
            class="px-3 py-6 text-center text-xs leading-relaxed text-slate-500"
          >
            当前工作区非常干净，暂无未提交的 Git 变更。
          </div>
        </div>
      </template>

      <!-- 标签 3：可配置 Subagent 名册与快捷委派 -->
      <template v-else>
        <div class="mb-2 flex items-center justify-between px-1 text-[11px] text-slate-400">
          <span>已加载 {{ subagents.length }} 个子 Agent</span>
          <button
            type="button"
            class="flex items-center gap-1 rounded-md border border-fuchsia-500/35 bg-fuchsia-500/15 px-2 py-0.5 text-[10px] text-fuchsia-200 hover:bg-fuchsia-500/30"
            @click="emit('createSubagent')"
          >
            <Plus class="h-3 w-3" />
            新建
          </button>
        </div>

        <div class="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
          <div
            v-for="sub in subagents"
            :key="`${sub.scope}-${sub.name}`"
            class="rounded-xl border p-2.5 transition"
            :class="
              sub.enabled
                ? 'border-fuchsia-500/25 bg-fuchsia-950/20'
                : 'border-slate-800 bg-slate-950/40 opacity-55'
            "
          >
            <div class="mb-1 flex items-center justify-between gap-1">
              <div class="flex min-w-0 items-center gap-1.5">
                <span class="font-mono-code truncate text-xs font-semibold text-fuchsia-200">
                  @{{ sub.name }}
                </span>
                <span
                  class="rounded px-1.5 py-0.2 text-[9px]"
                  :class="
                    sub.scope === 'workspace'
                      ? 'bg-cyan-500/20 text-cyan-200'
                      : sub.scope === 'builtin'
                        ? 'bg-violet-500/20 text-violet-200'
                        : 'bg-slate-800 text-slate-300'
                  "
                >
                  {{ sub.scope }}
                </span>
              </div>

              <span
                class="shrink-0 rounded-full px-1.5 py-0.5 text-[10px]"
                :class="
                  !sub.enabled
                    ? 'bg-slate-800 text-slate-400'
                    : sub.readonly
                      ? 'bg-cyan-500/15 text-cyan-300'
                      : 'bg-amber-500/15 text-amber-300'
                "
              >
                {{ !sub.enabled ? '已停用' : sub.readonly ? '只读' : '可读写' }}
              </span>
            </div>

            <div class="text-[11px] font-medium text-slate-200">{{ sub.title }} · {{ sub.role }}</div>
            <p class="mt-1 line-clamp-2 text-[11px] leading-relaxed text-slate-400">
              {{ sub.description }}
            </p>

            <div class="mt-2 flex items-center gap-1.5 border-t border-fuchsia-500/15 pt-2">
              <button
                type="button"
                :disabled="!sub.enabled"
                class="flex flex-1 items-center justify-center gap-1 rounded-lg bg-fuchsia-500/15 px-2 py-1 text-[10px] font-medium text-fuchsia-200 transition hover:bg-fuchsia-500/30 disabled:opacity-40"
                @click="emit('delegateSubagent', sub.name)"
              >
                <Send class="h-3 w-3" />
                委派任务
              </button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-lg border border-slate-700/80 bg-slate-900/70 px-2 py-1 text-[10px] text-slate-300 transition hover:border-cyan-400/50 hover:text-cyan-200"
                @click="emit('editSubagent', sub)"
              >
                <Settings2 class="h-3 w-3" />
                配置
              </button>
            </div>
          </div>
        </div>
      </template>
    </div>
  </aside>
</template>
