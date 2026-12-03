<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import {
  AlertTriangle,
  ArrowDown,
  Bot,
  Cpu,
  ShieldCheck,
  User,
  Zap,
} from 'lucide-vue-next'
import orionLogo from '@/assets/oclogo_dark.svg'
import ApprovalCard from '@/components/ApprovalCard.vue'
import SubagentCard from '@/components/SubagentCard.vue'
import ThinkingBlock from '@/components/ThinkingBlock.vue'
import ToolCallCard from '@/components/ToolCallCard.vue'
import type { ChatMessageRecord, PendingApprovalItem } from '@/types/protocol'
import { renderMarkdown } from '@/utils/markdown'

/**
 * 主对话时间线组件：
 * - 流式渲染用户/助手消息、思考块、工具时间线、Subagent 嵌套卡片与审批卡片；
 * - 支持智能吸底滚动（上滑阅读历史时暂停自动滚动并显示回底按钮）与代码块一键复制。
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
const isPinnedBottom = ref(true)

function handleScroll() {
  const el = scrollBox.value
  if (!el) return
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  isPinnedBottom.value = distanceFromBottom < 80
}

function scrollToBottom() {
  if (!scrollBox.value) return
  scrollBox.value.scrollTop = scrollBox.value.scrollHeight
  isPinnedBottom.value = true
}

// 仅当用户处于底部附近时自动跟随流式输出
watch(
  () => [
    props.messages.length,
    props.messages[props.messages.length - 1]?.content.length,
    props.messages[props.messages.length - 1]?.thinking.length,
    props.messages[props.messages.length - 1]?.tool_calls.length,
    props.pendingApprovals.length,
  ],
  async () => {
    if (!isPinnedBottom.value) return
    await nextTick()
    scrollToBottom()
  },
)

function visibleTools(msg: ChatMessageRecord) {
  return msg.tool_calls.filter((t) => t.tool_name !== 'delegate_task')
}

function formatEffort(effort?: string | null) {
  const map: Record<string, string> = {
    off: '思考关闭',
    low: '思考·低',
    medium: '思考·中',
    high: '思考·高',
  }
  return effort ? (map[effort] ?? effort) : ''
}

// 通过事件委托为所有 Markdown 代码块提供一键复制
async function handleProseClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  if (!target || !target.classList.contains('copy-code-btn')) return
  const shell = target.closest('.code-block-shell')
  const codeText = shell?.querySelector('pre code')?.textContent ?? ''
  if (!codeText) return

  try {
    await navigator.clipboard.writeText(codeText)
    target.textContent = '已复制 ✓'
    target.classList.add('copied')
    setTimeout(() => {
      target.textContent = '复制代码'
      target.classList.remove('copied')
    }, 1800)
  } catch {
    target.textContent = '复制失败'
  }
}
</script>

<template>
  <div class="relative flex min-h-0 flex-1 flex-col overflow-hidden">
    <div
      ref="scrollBox"
      class="min-h-0 flex-1 overflow-y-auto px-4 py-6"
      @scroll="handleScroll"
      @click="handleProseClick"
    >
      <div class="mx-auto w-full max-w-4xl space-y-6">
        <!-- 空状态极客欢迎屏 -->
        <div
          v-if="messages.length === 0"
          class="flex flex-col items-center justify-center py-14 text-center"
        >
          <img
            :src="orionLogo"
            alt="ORION Logo"
            class="mb-5 h-16 w-16 object-contain drop-shadow-[0_0_28px_rgba(168,85,247,0.65)]"
          />
          <h1 class="text-aurora mb-2 text-2xl font-bold tracking-tight">
            ORION Coding Agent Workbench
          </h1>
          <p class="max-w-xl text-sm leading-relaxed text-slate-400">
            基于 <span class="text-cyan-300">Pydantic AI</span> 与
            <span class="text-violet-300">Pydantic AI Harness</span> 构建的本地 AI 编程工作台，
            支持流式思考、Diff 级人工审批、多工作区热切换、完整 Skill 技能包与可编排 Subagent 协作。
          </p>

          <div class="mt-8 grid w-full max-w-3xl grid-cols-1 gap-3 sm:grid-cols-3">
            <div class="neon-border p-4 text-left">
              <ShieldCheck class="mb-2 h-5 w-5 text-amber-400" />
              <div class="text-xs font-semibold text-slate-100">精准 Diff 与子 Agent 审批</div>
              <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
                「编辑需审批」自动执行读取，主/子 Agent 敏感操作均先预览 Unified Diff 再放行。
              </p>
            </div>
            <div class="neon-border p-4 text-left">
              <Zap class="mb-2 h-5 w-5 text-cyan-400" />
              <div class="text-xs font-semibold text-slate-100">多文件 Skill 技能包</div>
              <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
                支持 Global / Workspace 双源技能包，内置可执行审计脚本与参考模板热编辑。
              </p>
            </div>
            <div class="neon-border p-4 text-left">
              <Bot class="mb-2 h-5 w-5 text-fuchsia-400" />
              <div class="text-xs font-semibold text-slate-100">可配置 Subagent 协作</div>
              <p class="mt-1 text-[11px] leading-relaxed text-slate-400">
                支持在侧边栏自定义 Prompt/权限、一键委派，并在对话中透视嵌套执行轨迹。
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
              <!-- 本轮实际生效的模型 / 模式 / 思考档位微标 -->
              <div
                v-if="msg.resolved_model || msg.execution_mode"
                class="font-mono-code mb-2.5 flex flex-wrap items-center gap-1.5 text-[10px]"
              >
                <span
                  v-if="msg.resolved_model"
                  class="rounded-md border border-cyan-500/25 bg-cyan-500/10 px-2 py-0.5 text-cyan-300"
                >
                  {{ msg.resolved_model }}
                </span>
                <span
                  v-if="msg.thinking_effort"
                  class="rounded-md border border-violet-500/25 bg-violet-500/10 px-2 py-0.5 text-violet-300"
                >
                  {{ formatEffort(msg.thinking_effort) }}
                </span>
                <span
                  v-if="msg.execution_mode"
                  class="rounded-md border px-2 py-0.5"
                  :class="
                    msg.execution_mode === 'approve_edits'
                      ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                      : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  "
                >
                  {{ msg.execution_mode === 'approve_edits' ? '编辑需审批' : '全自动' }}
                </span>
              </div>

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

    <!-- 用户上滑浏览历史时浮现的回底按钮 -->
    <button
      v-if="!isPinnedBottom"
      type="button"
      class="btn-aurora absolute right-6 bottom-4 flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs shadow-lg"
      @click="scrollToBottom"
    >
      <ArrowDown class="h-3.5 w-3.5" />
      回到底部
    </button>
  </div>
</template>
