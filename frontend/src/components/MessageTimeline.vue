<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import {
  AlertTriangle,
  Bot,
  Cpu,
  ShieldCheck,
  Sparkles,
  User,
  Zap,
} from 'lucide-vue-next'
import ApprovalCard from '@/components/ApprovalCard.vue'
import SubagentCard from '@/components/SubagentCard.vue'
import ThinkingBlock from '@/components/ThinkingBlock.vue'
import ToolCallCard from '@/components/ToolCallCard.vue'
import type { ChatMessageRecord, PendingApprovalItem } from '@/types/protocol'
import { renderMarkdown } from '@/utils/markdown'

/**
 * 主对话时间线组件：流式渲染用户消息、助手思考块、工具时间线、Subagent 嵌套卡片、
 * Markdown 回复与审批交互卡片。
 */
const props = defineProps<{
  messages: ChatMessageRecord[]
  pendingApprovals: PendingApprovalItem[]
  isStreaming: boolean
  streamError: string | null
}>()

const emit = defineEmits<{
  submitApprovals: [decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>]
}>()

const scrollBox = ref<HTMLElement | null>(null)

// 消息流更新时自动平滑滚至底部
watch(
  () => [
    props.messages.length,
    props.messages[props.messages.length - 1]?.content.length,
    props.messages[props.messages.length - 1]?.thinking.length,
    props.messages[props.messages.length - 1]?.tool_calls.length,
    props.pendingApprovals.length,
  ],
  async () => {
    await nextTick()
    if (scrollBox.value) {
      scrollBox.value.scrollTop = scrollBox.value.scrollHeight
    }
  },
)

function visibleTools(msg: ChatMessageRecord) {
  // delegate_task 已由专属 SubagentCard 展示，避免重复堆叠
  return msg.tool_calls.filter((t) => t.tool_name !== 'delegate_task')
}
</script>

<template>
  <div ref="scrollBox" class="min-h-0 flex-1 overflow-y-auto px-4 py-6">
    <div class="mx-auto w-full max-w-4xl space-y-6">
      <!-- 空状态极客欢迎屏 -->
      <div
        v-if="messages.length === 0"
        class="flex flex-col items-center justify-center py-14 text-center"
      >
        <div
          class="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400 via-violet-500 to-fuchsia-500 shadow-[0_0_45px_-6px_rgba(168,85,247,0.85)]"
        >
          <Sparkles class="h-8 w-8 text-white" />
        </div>
        <h1 class="text-aurora mb-2 text-2xl font-bold tracking-tight">
          ORION Coding Agent Workbench
        </h1>
        <p class="max-w-xl text-sm leading-relaxed text-slate-400">
          基于 <span class="text-cyan-300">Pydantic AI</span> 与
          <span class="text-violet-300">Pydantic AI Harness</span> 构建的本地 AI 编程工作台，
          支持流式思考、Diff 级人工审批、执行模式切换、Skill 热更新与 Subagent 多智能体协作。
        </p>

        <div class="mt-8 grid w-full max-w-3xl grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="neon-border p-4 text-left">
            <ShieldCheck class="mb-2 h-5 w-5 text-amber-400" />
            <div class="text-xs font-semibold text-slate-100">精准 Diff 审批流</div>
            <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
              「编辑需审批」自动执行读取，修改文件与 Shell 命令先预览 Diff 再放行。
            </p>
          </div>
          <div class="neon-border p-4 text-left">
            <Zap class="mb-2 h-5 w-5 text-cyan-400" />
            <div class="text-xs font-semibold text-slate-100">双源 Skills 热管理</div>
            <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
              按 Global / Workspace 来源预览并实时编辑 SKILL.md，下一轮即刻生效。
            </p>
          </div>
          <div class="neon-border p-4 text-left">
            <Bot class="mb-2 h-5 w-5 text-fuchsia-400" />
            <div class="text-xs font-semibold text-slate-100">Subagent 嵌套轨迹</div>
            <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
              主 Agent 可委派 explorer / reviewer / self 子 Agent 并在对话中透视执行过程。
            </p>
          </div>
        </div>
      </div>

      <!-- 对话消息列表 -->
      <template v-for="(msg, index) in messages" :key="msg.id">
        <!-- 用户消息 -->
        <div v-if="msg.role === 'user'" class="flex justify-end">
          <div class="flex max-w-[82%] items-start gap-3">
            <div
              class="rounded-2xl rounded-tr-sm border border-cyan-400/35 bg-gradient-to-br from-cyan-500/20 via-violet-500/20 to-fuchsia-500/20 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap text-slate-100 shadow-[0_8px_28px_-12px_rgba(34,211,238,0.45)]"
            >
              {{ msg.content }}
            </div>
            <div
              class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-cyan-400/40 bg-cyan-500/15 text-cyan-300"
            >
              <User class="h-4 w-4" />
            </div>
          </div>
        </div>

        <!-- 助手消息 -->
        <div v-else class="flex items-start gap-3">
          <div
            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 via-violet-500 to-fuchsia-500 text-white shadow-[0_0_20px_-4px_rgba(168,85,247,0.75)]"
          >
            <Cpu class="h-4 w-4" />
          </div>

          <div class="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-slate-800/90 bg-slate-900/55 p-4">
            <!-- 思考过程块 -->
            <ThinkingBlock
              v-if="msg.thinking"
              :content="msg.thinking"
              :duration-ms="msg.thinking_ms"
              :is-live="isStreaming && index === messages.length - 1 && !msg.content"
            />

            <!-- 普通工具调用卡片列表 -->
            <div v-if="visibleTools(msg).length > 0" class="mb-3 space-y-2">
              <ToolCallCard
                v-for="tool in visibleTools(msg)"
                :key="tool.tool_call_id"
                :tool="tool"
              />
            </div>

            <!-- Subagent 嵌套执行卡片列表 -->
            <div v-if="msg.subagents.length > 0" class="mb-3">
              <SubagentCard
                v-for="sub in msg.subagents"
                :key="sub.tool_call_id"
                :subagent="sub"
              />
            </div>

            <!-- Markdown 正文回复 -->
            <div
              v-if="msg.content"
              class="orion-prose"
              v-html="renderMarkdown(msg.content)"
            />

            <!-- 流式等待指示 -->
            <div
              v-else-if="isStreaming && index === messages.length - 1 && !msg.thinking && msg.tool_calls.length === 0"
              class="flex items-center gap-2 py-1 text-xs text-cyan-300"
            >
              <span class="h-2 w-2 animate-ping rounded-full bg-cyan-400" />
              <span>Agent 正在推理与规划工具调用…</span>
            </div>

            <!-- 底部 Token 用量微标 -->
            <div
              v-if="msg.usage && msg.usage.total_tokens > 0"
              class="font-mono-code mt-3 flex items-center gap-3 border-t border-slate-800/70 pt-2 text-[10px] text-slate-500"
            >
              <span>输入 {{ msg.usage.input_tokens }} tok</span>
              <span>输出 {{ msg.usage.output_tokens }} tok</span>
              <span>合计 {{ msg.usage.total_tokens }} tok</span>
            </div>
          </div>
        </div>
      </template>

      <!-- 当前挂起的工具审批交互卡片 -->
      <ApprovalCard
        v-if="pendingApprovals.length > 0"
        :approvals="pendingApprovals"
        :submitting="isStreaming"
        @submit="emit('submitApprovals', $event)"
      />

      <!-- 错误提示框 -->
      <div
        v-if="streamError"
        class="flex items-start gap-2.5 rounded-xl border border-rose-500/45 bg-rose-950/40 px-4 py-3 text-xs text-rose-200"
      >
        <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
        <div class="leading-relaxed">{{ streamError }}</div>
      </div>
    </div>
  </div>
</template>
