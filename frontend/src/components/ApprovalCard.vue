<script setup lang="ts">
import { reactive, ref } from 'vue'
import {
  Bot,
  Check,
  CheckCheck,
  FilePenLine,
  ShieldAlert,
  Terminal,
  X,
} from 'lucide-vue-next'
import type { PendingApprovalItem } from '@/types/protocol'
import { parseDiffLines } from '@/utils/diffParser'

/**
 * Human-in-the-Loop 工具 / 命令行审批卡片：
 * 展示文件 Unified Diff 或 Shell 命令详情，支持单项/批量批准与附带理由拒绝。
 */
const props = defineProps<{
  approvals: PendingApprovalItem[]
  submitting?: boolean
}>()

const emit = defineEmits<{
  submit: [decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>]
}>()

const decisionState = reactive<Record<string, boolean>>({})
const denyReason = ref('')

function decideAll(approved: boolean) {
  const decisions = props.approvals.map((item) => ({
    tool_call_id: item.tool_call_id,
    approved,
    message: !approved && denyReason.value.trim() ? denyReason.value.trim() : undefined,
  }))
  emit('submit', decisions)
  denyReason.value = ''
}

function decideSingle(item: PendingApprovalItem, approved: boolean) {
  if (props.approvals.length === 1) {
    emit('submit', [
      {
        tool_call_id: item.tool_call_id,
        approved,
        message: !approved && denyReason.value.trim() ? denyReason.value.trim() : undefined,
      },
    ])
    denyReason.value = ''
    return
  }
  decisionState[item.tool_call_id] = approved
  const allChosen = props.approvals.every((a) => typeof decisionState[a.tool_call_id] === 'boolean')
  if (allChosen) {
    emit(
      'submit',
      props.approvals.map((a) => ({
        tool_call_id: a.tool_call_id,
        approved: decisionState[a.tool_call_id],
        message:
          !decisionState[a.tool_call_id] && denyReason.value.trim()
            ? denyReason.value.trim()
            : undefined,
      })),
    )
    denyReason.value = ''
  }
}
</script>

<template>
  <div v-if="approvals.length > 0" class="neon-border-amber my-3 overflow-hidden p-4">
    <!-- 顶部警示横栏 -->
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2.5">
        <div
          class="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-amber-500 to-rose-500 text-white shadow-[0_0_20px_-4px_rgba(245,158,11,0.8)]"
        >
          <ShieldAlert class="h-4 w-4" />
        </div>
        <div>
          <div class="text-sm font-semibold text-amber-100">
            等待用户审批 · {{ approvals.length }} 项敏感操作
          </div>
          <div class="text-xs text-amber-200/75">
            当前处于「编辑需审批」模式，请审查以下变更或命令后决定是否放行。
          </div>
        </div>
      </div>

      <div v-if="approvals.length > 1" class="flex items-center gap-2">
        <button
          type="button"
          :disabled="submitting"
          class="flex items-center gap-1 rounded-lg border border-rose-500/45 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-200 transition hover:bg-rose-500/30 disabled:opacity-40"
          @click="decideAll(false)"
        >
          <X class="h-3.5 w-3.5" />
          全部拒绝
        </button>
        <button
          type="button"
          :disabled="submitting"
          class="flex items-center gap-1 rounded-lg bg-gradient-to-r from-emerald-500 to-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:brightness-110 disabled:opacity-40"
          @click="decideAll(true)"
        >
          <CheckCheck class="h-3.5 w-3.5" />
          全部批准
        </button>
      </div>
    </div>

    <!-- 待审批工具明细列表 -->
    <div class="space-y-3">
      <div
        v-for="item in approvals"
        :key="item.tool_call_id"
        class="overflow-hidden rounded-xl border border-amber-500/25 bg-[#090d1a]/95"
      >
        <div
          class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/90 bg-slate-900/70 px-3.5 py-2"
        >
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <Terminal v-if="item.category === 'shell'" class="h-4 w-4 text-fuchsia-400" />
            <FilePenLine v-else class="h-4 w-4 text-amber-400" />
            <span class="font-mono-code font-semibold text-slate-100">{{ item.tool_name }}</span>
            <span
              v-if="item.agent_path && item.agent_path.length > 0"
              class="flex items-center gap-1 rounded-full border border-fuchsia-400/45 bg-fuchsia-500/20 px-2 py-0.5 text-[10px] font-medium text-fuchsia-200"
            >
              <Bot class="h-3 w-3" />
              来自 Subagent @{{ item.agent_path.join(' → @') }}
            </span>
            <span
              v-if="item.target_path"
              class="font-mono-code rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-200"
            >
              {{ item.target_path }}
            </span>
          </div>

          <div class="flex items-center gap-2">
            <button
              type="button"
              :disabled="submitting"
              class="flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition disabled:opacity-40"
              :class="
                decisionState[item.tool_call_id] === false
                  ? 'border-rose-400 bg-rose-500/35 text-white'
                  : 'border-rose-500/40 bg-rose-500/10 text-rose-200 hover:bg-rose-500/25'
              "
              @click="decideSingle(item, false)"
            >
              <X class="h-3.5 w-3.5" />
              拒绝
            </button>
            <button
              type="button"
              :disabled="submitting"
              class="flex items-center gap-1 rounded-lg border px-3 py-1 text-xs font-semibold transition disabled:opacity-40"
              :class="
                decisionState[item.tool_call_id] === true
                  ? 'border-emerald-300 bg-emerald-400 text-slate-950'
                  : 'border-emerald-400/50 bg-gradient-to-r from-emerald-500/25 to-cyan-500/25 text-emerald-200 hover:from-emerald-500/45 hover:to-cyan-500/45'
              "
              @click="decideSingle(item, true)"
            >
              <Check class="h-3.5 w-3.5" />
              批准执行
            </button>
          </div>
        </div>

        <!-- 命令行预览 -->
        <div v-if="item.command" class="p-3">
          <div class="mb-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
            待执行 Shell 命令
          </div>
          <pre
            class="font-mono-code overflow-x-auto rounded-lg border border-fuchsia-500/30 bg-black/60 px-3 py-2.5 text-xs text-cyan-200"
          >$ {{ item.command }}</pre>
        </div>

        <!-- 文件 Unified Diff 预览 -->
        <div v-else-if="item.diff_preview" class="max-h-72 overflow-auto">
          <table class="font-mono-code w-full border-collapse text-[11px] leading-relaxed">
            <tbody>
              <tr
                v-for="(line, idx) in parseDiffLines(item.diff_preview)"
                :key="idx"
                :class="{
                  'bg-emerald-500/15 text-emerald-200': line.kind === 'add',
                  'bg-rose-500/15 text-rose-200': line.kind === 'remove',
                  'bg-violet-500/15 text-violet-300': line.kind === 'hunk',
                  'bg-slate-900/90 text-slate-400': line.kind === 'meta',
                  'text-slate-300': line.kind === 'context',
                }"
              >
                <td class="w-10 select-none border-r border-slate-800/80 px-2 text-right text-[10px] text-slate-500">
                  {{ line.oldLine ?? '' }}
                </td>
                <td class="w-10 select-none border-r border-slate-800/80 px-2 text-right text-[10px] text-slate-500">
                  {{ line.newLine ?? '' }}
                </td>
                <td class="px-3 whitespace-pre">{{ line.content }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 兜底 JSON 参数预览 -->
        <pre
          v-else
          class="font-mono-code max-h-48 overflow-auto p-3 text-[11px] text-slate-300"
        >{{ JSON.stringify(item.args, null, 2) }}</pre>
      </div>
    </div>

    <!-- 可选拒绝说明输入框 -->
    <div class="mt-3 flex items-center gap-2">
      <input
        v-model="denyReason"
        type="text"
        placeholder="可选：拒绝时附带修改建议（将直接反馈给 Agent 调整方案）"
        class="w-full rounded-lg border border-slate-700/80 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-amber-400/60"
      />
    </div>
  </div>
</template>
