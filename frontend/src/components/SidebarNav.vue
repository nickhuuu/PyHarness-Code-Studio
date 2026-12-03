<script setup lang="ts">
import { ref } from 'vue'
import {
  BookMarked,
  Bot,
  FolderTree,
  MessageSquare,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
} from 'lucide-vue-next'
import WorkspaceTreeNode from '@/components/WorkspaceTreeNode.vue'
import type { SessionSummary, SubagentDescriptor, WorkspaceNode } from '@/types/protocol'

/**
 * 左侧极客工作台导航栏：集合会话列表、演示目录文件树、Subagent 名册与 Skills 管理入口。
 */
defineProps<{
  activeView: 'chat' | 'skills'
  sessions: SessionSummary[]
  activeSessionId: string | null
  workspaceTree: WorkspaceNode[]
  subagents: SubagentDescriptor[]
  skillCount: number
}>()

const emit = defineEmits<{
  'update:activeView': [view: 'chat' | 'skills']
  createSession: []
  selectSession: [id: string]
  deleteSession: [id: string]
  openFile: [path: string]
  refreshTree: []
}>()

const lowerTab = ref<'files' | 'subagents'>('files')
</script>

<template>
  <aside
    class="glass-panel flex h-full w-72 shrink-0 flex-col border-r border-violet-500/20 bg-[#080b18]/90"
  >
    <!-- 品牌抬头 -->
    <div class="flex items-center justify-between border-b border-slate-800/80 px-4 py-3.5">
      <div class="flex items-center gap-2.5">
        <div
          class="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-violet-500 to-fuchsia-500 shadow-[0_0_20px_-4px_rgba(168,85,247,0.8)]"
        >
          <Sparkles class="h-4 w-4 text-white" />
        </div>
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
    <div class="flex max-h-[38%] flex-col border-b border-slate-800/80 px-2.5 py-2.5">
      <div class="mb-1.5 flex items-center justify-between px-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
        <span>历史会话</span>
        <span>{{ sessions.length }}</span>
      </div>

      <div class="space-y-1 overflow-y-auto pr-1">
        <div
          v-for="sess in sessions"
          :key="sess.id"
          class="group flex cursor-pointer items-center justify-between rounded-xl px-2.5 py-2 text-xs transition"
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

    <!-- 下半部分：演示工作区文件树 / Subagent 名册切换 -->
    <div class="flex min-h-0 flex-1 flex-col px-2.5 py-2.5">
      <div class="mb-2 flex items-center justify-between gap-1 rounded-lg bg-slate-900/90 p-1">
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
          <FolderTree class="h-3.5 w-3.5" />
          工作区文件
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
          <Bot class="h-3.5 w-3.5" />
          Subagents
        </button>

        <button
          v-if="lowerTab === 'files'"
          type="button"
          title="刷新文件树"
          class="rounded-md p-1 text-slate-400 transition hover:bg-slate-800 hover:text-cyan-300"
          @click="emit('refreshTree')"
        >
          <RefreshCw class="h-3 w-3" />
        </button>
      </div>

      <!-- 文件树 -->
      <div v-if="lowerTab === 'files'" class="min-h-0 flex-1 overflow-y-auto pr-1">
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

      <!-- Subagent 名册展示 -->
      <div v-else class="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
        <div
          v-for="sub in subagents"
          :key="sub.name"
          class="rounded-xl border border-fuchsia-500/25 bg-fuchsia-950/20 p-2.5"
        >
          <div class="mb-1 flex items-center justify-between">
            <span class="font-mono-code text-xs font-semibold text-fuchsia-200">
              @{{ sub.name }}
            </span>
            <span
              class="rounded-full px-1.5 py-0.5 text-[10px]"
              :class="
                sub.readonly
                  ? 'bg-cyan-500/15 text-cyan-300'
                  : 'bg-amber-500/15 text-amber-300'
              "
            >
              {{ sub.readonly ? '只读' : '可读写' }}
            </span>
          </div>
          <div class="text-[11px] font-medium text-slate-200">{{ sub.title }} · {{ sub.role }}</div>
          <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
            {{ sub.description }}
          </p>
        </div>
      </div>
    </div>
  </aside>
</template>
