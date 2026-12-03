<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Loader2,
  Sparkles,
  Wrench,
} from 'lucide-vue-next'
import type { SubagentRunRecord } from '@/types/protocol'

/**
 * 加分项：Subagent 委派执行嵌套可视化卡片。
 * 实时展示子 Agent 名称、委派任务、内部工具调用与思考事件流，以及最终返回的调研/审查结果。
 */
const props = defineProps<{
  subagent: SubagentRunRecord
}>()

const expanded = ref(props.subagent.status === 'running')

const toolSteps = computed(() =>
  props.subagent.events.filter((e) => e.kind === 'tool_call' || e.kind === 'tool_result'),
)

const thinkingPreview = computed(() =>
  props.subagent.events
    .filter((e) => e.kind === 'thinking')
    .map((e) => e.content ?? '')
    .join(''),
)
</script>

<template>
  <div class="neon-border-subagent my-2.5 overflow-hidden">
    <button
      type="button"
      class="flex w-full items-center justify-between gap-3 px-3.5 py-2.5 text-left transition hover:bg-fuchsia-500/10"
      @click="expanded = !expanded"
    >
      <div class="flex min-w-0 items-center gap-2.5">
        <div
          class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-500 text-white shadow-[0_0_16px_-4px_rgba(236,72,153,0.75)]"
        >
          <Bot class="h-4 w-4" />
        </div>
        <div class="min-w-0">
          <div class="flex items-center gap-2">
            <span class="font-mono-code text-xs font-semibold text-fuchsia-200">
              Subagent · @{{ subagent.agent_name }}
            </span>
            <span class="rounded-full bg-fuchsia-500/20 px-2 py-0.5 text-[10px] text-fuchsia-200">
              {{ toolSteps.filter((s) => s.kind === 'tool_call').length }} 次工具调用
            </span>
          </div>
          <div class="truncate text-xs text-slate-300/90" :title="subagent.task">
            {{ subagent.task }}
          </div>
        </div>
      </div>

      <div class="flex shrink-0 items-center gap-2">
        <span
          v-if="subagent.duration_ms > 0"
          class="font-mono-code flex items-center gap-1 text-[10px] text-slate-400"
        >
          <Clock class="h-3 w-3" />
          {{ subagent.duration_ms }}ms
        </span>
        <span
          v-if="subagent.status === 'running'"
          class="flex items-center gap-1 rounded-full bg-fuchsia-500/20 px-2 py-0.5 text-[10px] font-medium text-fuchsia-200"
        >
          <Loader2 class="h-3 w-3 animate-spin" />
          协作执行中
        </span>
        <span
          v-else
          class="flex items-center gap-1 rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-medium text-emerald-300"
        >
          <CheckCircle2 class="h-3 w-3" />
          已汇报
        </span>
        <component :is="expanded ? ChevronDown : ChevronRight" class="h-4 w-4 text-fuchsia-300" />
      </div>
    </button>

    <div
      v-if="expanded"
      class="space-y-2.5 border-t border-fuchsia-500/25 bg-[#090a19]/85 px-3.5 py-3 text-xs"
    >
      <!-- 子 Agent 内部思考流 -->
      <div
        v-if="thinkingPreview"
        class="rounded-lg border border-violet-500/25 bg-violet-950/30 p-2.5"
      >
        <div class="mb-1 flex items-center gap-1 text-[10px] font-semibold text-violet-300">
          <Sparkles class="h-3 w-3" />
          子 Agent 内部推理
        </div>
        <div class="font-mono-code max-h-32 overflow-y-auto text-[11px] whitespace-pre-wrap text-violet-100/80">
          {{ thinkingPreview }}
        </div>
      </div>

      <!-- 子 Agent 内部工具轨迹 -->
      <div v-if="toolSteps.length > 0" class="space-y-1.5">
        <div class="text-[10px] font-semibold tracking-wider text-fuchsia-300/80 uppercase">
          内部执行轨迹
        </div>
        <div
          v-for="(evt, idx) in toolSteps"
          :key="idx"
          class="flex items-start gap-2 rounded-lg border border-slate-800/90 bg-slate-950/75 px-2.5 py-1.5"
        >
          <Wrench class="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
          <div class="min-w-0 flex-1">
            <template v-if="evt.kind === 'tool_call'">
              <span class="font-mono-code font-medium text-cyan-200">{{ evt.tool_name }}</span>
              <span class="font-mono-code ml-2 text-[11px] text-slate-400">
                {{ JSON.stringify(evt.args ?? {}) }}
              </span>
            </template>
            <template v-else>
              <span class="text-[11px] text-emerald-300">返回结果：</span>
              <span class="font-mono-code text-[11px] text-slate-400">
                {{ (evt.output ?? '').slice(0, 180) }}
              </span>
            </template>
          </div>
        </div>
      </div>

      <!-- 子 Agent 最终汇报摘要 -->
      <div v-if="subagent.summary">
        <div class="mb-1 text-[10px] font-semibold tracking-wider text-emerald-300/90 uppercase">
          汇报给主 Agent 的摘要
        </div>
        <pre
          class="font-mono-code max-h-48 overflow-auto rounded-lg border border-emerald-500/20 bg-slate-950/90 p-2.5 text-[11px] whitespace-pre-wrap text-slate-200"
        >{{ subagent.summary }}</pre>
      </div>
    </div>
  </div>
</template>
