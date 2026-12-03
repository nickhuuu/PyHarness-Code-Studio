<script setup lang="ts">
import { GitCompare, RotateCcw, ShieldCheck, ShieldOff, X } from 'lucide-vue-next'
import type { GitFileDiffResponse } from '@/types/protocol'
import { parseDiffLines } from '@/utils/diffParser'

/**
 * Git 变更文件级 Unified Diff 审查与安全回滚弹窗。
 */
defineProps<{
  diffData: GitFileDiffResponse | null
  reverting?: boolean
  locked?: boolean
}>()

const emit = defineEmits<{
  close: []
  revert: [path: string]
}>()
</script>

<template>
  <div
    v-if="diffData"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
    @click.self="emit('close')"
  >
    <div class="neon-border flex max-h-[86vh] w-full max-w-4xl flex-col overflow-hidden">
      <!-- 顶部文件信息与安全回滚按钮 -->
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/90 bg-slate-900/90 px-4 py-3"
      >
        <div class="flex flex-wrap items-center gap-2">
          <GitCompare class="h-4 w-4 text-cyan-400" />
          <span class="font-mono-code text-xs font-semibold text-slate-100">{{ diffData.path }}</span>

          <span
            v-if="diffData.agent_modified && diffData.had_user_edits_before_agent"
            class="flex items-center gap-1 rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] text-amber-200"
          >
            <ShieldCheck class="h-3 w-3" />
            回滚将保留您原有的未提交修改
          </span>
          <span
            v-else-if="diffData.agent_modified"
            class="rounded-full bg-cyan-500/20 px-2 py-0.5 text-[10px] text-cyan-200"
          >
            Agent 本次修改
          </span>
          <span
            v-else
            class="flex items-center gap-1 rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300"
          >
            <ShieldOff class="h-3 w-3 text-amber-400" />
            仅用户本地未提交修改（受保护）
          </span>
        </div>

        <div class="flex items-center gap-2">
          <button
            type="button"
            :disabled="!diffData.safe_to_revert || reverting || locked"
            :title="
              !diffData.safe_to_revert
                ? '此文件非 Agent 修改，已禁用回滚以保护您的本地改动'
                : locked
                  ? '存在进行中任务或待审批操作，暂不可回滚'
                  : '安全回滚 Agent 对此文件的修改'
            "
            class="flex items-center gap-1 rounded-lg border border-amber-500/45 bg-amber-500/15 px-3 py-1 text-xs font-medium text-amber-200 transition hover:bg-amber-500/30 disabled:cursor-not-allowed disabled:opacity-40"
            @click="emit('revert', diffData.path)"
          >
            <RotateCcw class="h-3.5 w-3.5" />
            安全回滚此文件
          </button>

          <button
            type="button"
            class="rounded-lg p-1 text-slate-400 transition hover:bg-slate-800 hover:text-white"
            @click="emit('close')"
          >
            <X class="h-4 w-4" />
          </button>
        </div>
      </div>

      <!-- Unified Diff 表格视图 -->
      <div class="min-h-0 flex-1 overflow-auto bg-[#070a15]">
        <table class="font-mono-code w-full border-collapse text-xs leading-relaxed">
          <tbody>
            <tr
              v-for="(line, idx) in parseDiffLines(diffData.diff)"
              :key="idx"
              :class="{
                'bg-emerald-500/15 text-emerald-200': line.kind === 'add',
                'bg-rose-500/15 text-rose-200': line.kind === 'remove',
                'bg-violet-500/15 text-violet-300': line.kind === 'hunk',
                'bg-slate-900/90 text-slate-400': line.kind === 'meta',
                'text-slate-300': line.kind === 'context',
              }"
            >
              <td class="w-11 select-none border-r border-slate-800/80 px-2 text-right text-[10px] text-slate-500">
                {{ line.oldLine ?? '' }}
              </td>
              <td class="w-11 select-none border-r border-slate-800/80 px-2 text-right text-[10px] text-slate-500">
                {{ line.newLine ?? '' }}
              </td>
              <td class="px-3 whitespace-pre">{{ line.content }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
