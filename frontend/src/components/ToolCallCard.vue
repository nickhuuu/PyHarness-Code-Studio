<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  FileCode2,
  FilePenLine,
  Loader2,
  Search,
  ShieldAlert,
  Terminal,
  Wrench,
  XCircle,
} from 'lucide-vue-next'
import type { ToolCallRecord } from '@/types/protocol'

/**
 * 单个工具调用状态卡片：按工具类别区分视觉徽章，支持折叠查看完整入参与输出。
 */
const props = defineProps<{
  tool: ToolCallRecord
}>()

const expanded = ref(false)

const toolMeta = computed(() => {
  const name = props.tool.tool_name
  if (name === 'read_file' || name === 'file_info') {
    return { icon: FileCode2, label: '读取文件', accent: 'text-cyan-300 border-cyan-500/30 bg-cyan-500/10' }
  }
  if (name === 'list_directory' || name === 'search_files' || name === 'find_files') {
    return { icon: Search, label: '检索工作区', accent: 'text-sky-300 border-sky-500/30 bg-sky-500/10' }
  }
  if (name === 'edit_file' || name === 'write_file' || name === 'create_directory') {
    return { icon: FilePenLine, label: '修改文件', accent: 'text-amber-300 border-amber-500/35 bg-amber-500/10' }
  }
  if (name === 'run_command' || name === 'start_command' || name === 'shell') {
    return { icon: Terminal, label: '执行命令', accent: 'text-fuchsia-300 border-fuchsia-500/35 bg-fuchsia-500/10' }
  }
  if (name.includes('skill') || name === 'load_capability') {
    return { icon: BookOpen, label: '加载 Skill', accent: 'text-emerald-300 border-emerald-500/35 bg-emerald-500/10' }
  }
  return { icon: Wrench, label: name, accent: 'text-slate-300 border-slate-500/30 bg-slate-500/10' }
})

const summaryArg = computed(() => {
  const args = props.tool.args || {}
  if (typeof args.path === 'string') return args.path
  if (typeof args.command === 'string') return args.command
  if (typeof args.pattern === 'string') return `/${args.pattern}/`
  if (typeof args.name === 'string') return args.name
  if (typeof args.capability_name === 'string') return args.capability_name
  const keys = Object.keys(args)
  return keys.length > 0 ? JSON.stringify(args).slice(0, 72) : ''
})
</script>

<template>
  <div
    class="overflow-hidden rounded-xl border border-slate-700/60 bg-slate-900/70 transition hover:border-violet-500/40"
  >
    <button
      type="button"
      class="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs"
      @click="expanded = !expanded"
    >
      <div class="flex min-w-0 items-center gap-2">
        <span
          class="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border"
          :class="toolMeta.accent"
        >
          <component :is="toolMeta.icon" class="h-3.5 w-3.5" />
        </span>

        <span class="font-mono-code shrink-0 font-medium text-slate-100">
          {{ tool.tool_name }}
        </span>
        <span
          v-if="summaryArg"
          class="font-mono-code truncate text-[11px] text-slate-400"
          :title="summaryArg"
        >
          {{ summaryArg }}
        </span>
      </div>

      <div class="flex shrink-0 items-center gap-2">
        <span
          v-if="tool.duration_ms > 0"
          class="font-mono-code flex items-center gap-1 text-[10px] text-slate-400"
        >
          <Clock class="h-3 w-3" />
          {{ tool.duration_ms }}ms
        </span>

        <span
          v-if="tool.status === 'running'"
          class="flex items-center gap-1 rounded-full bg-cyan-500/15 px-2 py-0.5 text-[10px] font-medium text-cyan-300"
        >
          <Loader2 class="h-3 w-3 animate-spin" />
          执行中
        </span>
        <span
          v-else-if="tool.status === 'awaiting_approval'"
          class="flex items-center gap-1 rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-medium text-amber-300"
        >
          <ShieldAlert class="h-3 w-3" />
          待审批
        </span>
        <span
          v-else-if="tool.status === 'denied'"
          class="flex items-center gap-1 rounded-full bg-rose-500/20 px-2 py-0.5 text-[10px] font-medium text-rose-300"
        >
          <XCircle class="h-3 w-3" />
          已拒绝
        </span>
        <span
          v-else
          class="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300"
        >
          <CheckCircle2 class="h-3 w-3" />
          完成
        </span>

        <component :is="expanded ? ChevronDown : ChevronRight" class="h-3.5 w-3.5 text-slate-400" />
      </div>
    </button>

    <div
      v-if="expanded"
      class="space-y-2 border-t border-slate-800/80 bg-[#070a14]/90 px-3.5 py-2.5 text-xs"
    >
      <div>
        <div class="mb-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
          调用参数
        </div>
        <pre
          class="font-mono-code max-h-40 overflow-auto rounded-lg border border-slate-800 bg-slate-950/90 p-2 text-[11px] text-cyan-200/90"
        >{{ JSON.stringify(tool.args, null, 2) }}</pre>
      </div>

      <div v-if="tool.output">
        <div class="mb-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
          执行输出
        </div>
        <pre
          class="font-mono-code max-h-56 overflow-auto rounded-lg border border-slate-800 bg-slate-950/90 p-2 text-[11px] whitespace-pre-wrap text-slate-300"
        >{{ tool.output }}</pre>
      </div>
    </div>
  </div>
</template>
