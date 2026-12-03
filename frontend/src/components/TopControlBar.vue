<script setup lang="ts">
import { Brain, Cpu, FolderGit2, KeyRound, ShieldCheck, Zap } from 'lucide-vue-next'
import type { ExecutionMode, SettingsStatus, ThinkingEffort } from '@/types/protocol'

/**
 * 顶部控制栏：单行紧凑排布执行模式、思考强度、当前工作区徽标、模型与 API 密钥状态。
 */
defineProps<{
  executionMode: ExecutionMode
  thinkingEffort: ThinkingEffort
  model: string
  settings: SettingsStatus | null
  disabled?: boolean
}>()

const emit = defineEmits<{
  changeMode: [mode: ExecutionMode]
  changeThinking: [effort: ThinkingEffort]
  changeModel: [model: string]
  openSettings: []
}>()

const thinkingOptions: Array<{ value: ThinkingEffort; label: string }> = [
  { value: 'off', label: '关闭' },
  { value: 'low', label: '低' },
  { value: 'medium', label: '中' },
  { value: 'high', label: '高' },
]
</script>

<template>
  <header
    class="glass-panel flex flex-wrap items-center justify-between gap-2 border-b border-violet-500/20 bg-[#080c1a]/85 px-4 py-2"
  >
    <!-- 左侧：执行模式 + 思考强度 -->
    <div class="flex flex-wrap items-center gap-2">
      <div
        class="flex items-center rounded-xl border border-slate-700/70 bg-slate-950/80 p-0.5"
        title="「编辑需审批」自动执行读取，修改文件与命令行前请求批准；「全自动」在当前工作区内自动读写"
      >
        <button
          type="button"
          :disabled="disabled"
          class="flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium transition disabled:opacity-50"
          :class="
            executionMode === 'approve_edits'
              ? 'bg-gradient-to-r from-amber-500/30 to-rose-500/30 text-amber-200 shadow-[0_0_0_1px_rgba(245,158,11,0.5)_inset]'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="emit('changeMode', 'approve_edits')"
        >
          <ShieldCheck class="h-3.5 w-3.5" />
          编辑需审批
        </button>

        <button
          type="button"
          :disabled="disabled"
          class="flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium transition disabled:opacity-50"
          :class="
            executionMode === 'full_auto'
              ? 'bg-gradient-to-r from-emerald-500/30 to-cyan-500/30 text-emerald-200 shadow-[0_0_0_1px_rgba(16,185,129,0.5)_inset]'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="emit('changeMode', 'full_auto')"
        >
          <Zap class="h-3.5 w-3.5" />
          全自动
        </button>
      </div>

      <div class="flex items-center gap-0.5 rounded-xl border border-slate-700/70 bg-slate-950/80 p-0.5">
        <span class="flex items-center gap-1 px-1.5 text-[11px] text-violet-300">
          <Brain class="h-3.5 w-3.5" />
          思考
        </span>
        <button
          v-for="opt in thinkingOptions"
          :key="opt.value"
          type="button"
          :disabled="disabled"
          class="rounded-lg px-2 py-1 text-xs font-medium transition disabled:opacity-50"
          :class="
            thinkingEffort === opt.value
              ? 'bg-gradient-to-r from-violet-500/35 to-fuchsia-500/35 text-violet-100 shadow-[0_0_0_1px_rgba(168,85,247,0.55)_inset]'
              : 'text-slate-400 hover:text-slate-200'
          "
          @click="emit('changeThinking', opt.value)"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- 右侧：当前工作区徽标 + 模型 + API 状态 -->
    <div class="flex items-center gap-2">
      <div
        v-if="settings?.workspace_name"
        class="font-mono-code hidden items-center gap-1.5 rounded-xl border border-cyan-500/25 bg-cyan-950/30 px-2.5 py-1 text-[11px] text-cyan-200 xl:flex"
        :title="settings.workspace_dir"
      >
        <FolderGit2 class="h-3.5 w-3.5 text-cyan-400" />
        {{ settings.workspace_name }}
      </div>

      <div class="flex items-center gap-1 rounded-xl border border-slate-700/70 bg-slate-950/80 px-2 py-1">
        <Cpu class="h-3.5 w-3.5 text-cyan-400" />
        <select
          :value="model"
          :disabled="disabled"
          class="font-mono-code bg-transparent text-xs text-slate-200 outline-none"
          @change="emit('changeModel', ($event.target as HTMLSelectElement).value)"
        >
          <option
            v-for="m in settings?.available_models ?? ['deepseek-chat', 'deepseek-reasoner']"
            :key="m"
            :value="m"
            class="bg-slate-950 text-slate-100"
          >
            {{ m }}
          </option>
        </select>
      </div>

      <button
        type="button"
        class="flex items-center gap-1.5 rounded-xl border px-2.5 py-1 text-xs font-medium transition"
        :class="
          settings?.api_key_configured
            ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200 hover:bg-emerald-500/20'
            : 'border-amber-500/50 bg-amber-500/15 text-amber-200 hover:bg-amber-500/25'
        "
        @click="emit('openSettings')"
      >
        <span
          class="h-2 w-2 rounded-full"
          :class="
            settings?.api_key_configured
              ? 'bg-emerald-400 shadow-[0_0_8px_#34d399]'
              : 'animate-pulse bg-amber-400'
          "
        />
        <KeyRound class="h-3.5 w-3.5" />
        <span>{{ settings?.api_key_configured ? 'API 就绪' : '配置 Key' }}</span>
      </button>
    </div>
  </header>
</template>
