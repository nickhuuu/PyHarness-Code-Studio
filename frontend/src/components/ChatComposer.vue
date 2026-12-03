<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowUp, ShieldAlert, Sparkles, Square } from 'lucide-vue-next'

/**
 * 底部对话输入区：支持外部预填指令（引用 Skill / 委派 Subagent）、按当前工作区动态推荐快捷指令。
 */
const props = defineProps<{
  isStreaming: boolean
  hasPendingApproval: boolean
  apiKeyConfigured: boolean
  workspaceName?: string
  prefillText?: string
}>()

const emit = defineEmits<{
  send: [content: string]
  stop: []
  openSettings: []
  consumedPrefill: []
}>()

const inputText = ref('')
const textareaRef = ref<HTMLTextAreaElement | null>(null)

watch(
  () => props.prefillText,
  async (val) => {
    if (val) {
      inputText.value = val
      emit('consumedPrefill')
      await nextTick()
      textareaRef.value?.focus()
    }
  },
)

const quickPrompts = computed(() => {
  if (props.workspaceName === 'demo-todo-app') {
    return [
      {
        label: '按 Todo 领域 Skill 修复优先级排序',
        text: '请加载 todo-domain-rules 技能包，检查 todo_store.py 与 test_todo_store.py，修复未完成任务排序缺陷并运行校验脚本与 pytest。',
      },
      {
        label: '委派 @domain-architect 审查领域模型',
        text: '请通过 delegate_task 委派工作区专属子 Agent @domain-architect 审查 todo_store.py 的数据结构与扩展性。',
      },
      {
        label: '使用 code-review 脚本执行静态审计',
        text: '请加载 code-review 技能包，运行其附属的 scripts/static_audit.py 脚本对当前工作区执行静态审计并输出分级报告。',
      },
    ]
  }
  return [
    {
      label: '修复演示项目 Bug 并跑测试',
      text: '请先阅读 calculator.py 和 test_calculator.py，找出其中的 Bug 并修复，然后运行 pytest 验证全部测试通过。',
    },
    {
      label: '使用 code-review 技能包脚本审计',
      text: '请加载 code-review 技能包，按协议运行 scripts/static_audit.py 静态审计脚本并结合 references/review_checklist.md 输出结构化审查报告。',
    },
    {
      label: '委派 Subagent 调研与审查',
      text: '请先委派 explorer 子 Agent 调研演示工作区的目录与代码结构，再委派 reviewer 子 Agent 对 calculator.py 给出结构化代码审查报告。',
    },
  ]
})

function handleSend() {
  if (!inputText.value.trim() || props.isStreaming || props.hasPendingApproval) return
  emit('send', inputText.value.trim())
  inputText.value = ''
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-4xl px-4 pt-2 pb-4">
    <!-- 未配置 API Key 引导横幅 -->
    <div
      v-if="!apiKeyConfigured"
      class="mb-2.5 flex items-center justify-between rounded-xl border border-amber-500/40 bg-amber-950/40 px-3.5 py-2 text-xs text-amber-200"
    >
      <div class="flex items-center gap-2">
        <ShieldAlert class="h-4 w-4 shrink-0 text-amber-400" />
        <span>尚未检测到 API Key，请在项目根目录 <code>.env</code> 中配置或点击右侧临时填写。</span>
      </div>
      <button
        type="button"
        class="shrink-0 rounded-lg bg-amber-500/20 px-2.5 py-1 font-medium text-amber-200 transition hover:bg-amber-500/35"
        @click="emit('openSettings')"
      >
        配置密钥
      </button>
    </div>

    <!-- 动态快捷演示场景芯片 -->
    <div class="mb-2 flex flex-wrap gap-1.5">
      <button
        v-for="item in quickPrompts"
        :key="item.label"
        type="button"
        :disabled="isStreaming || hasPendingApproval"
        class="flex items-center gap-1.5 rounded-full border border-violet-500/25 bg-slate-900/75 px-3 py-1 text-[11px] text-slate-300 transition hover:border-cyan-400/50 hover:bg-violet-950/50 hover:text-cyan-200 disabled:opacity-40"
        @click="inputText = item.text"
      >
        <Sparkles class="h-3 w-3 text-fuchsia-400" />
        <span>{{ item.label }}</span>
      </button>
    </div>

    <!-- 极光霓虹输入盒 -->
    <div
      class="neon-border flex flex-col gap-2 p-2.5 transition focus-within:border-cyan-400/60 focus-within:shadow-[0_0_32px_-8px_rgba(34,211,238,0.45)]"
    >
      <textarea
        ref="textareaRef"
        v-model="inputText"
        rows="2"
        :disabled="hasPendingApproval"
        :placeholder="
          hasPendingApproval
            ? '请先完成上方高亮卡片的工具审批操作（批准或拒绝），随后可继续对话…'
            : '输入编程指令，或从左侧点击 Subagent 委派 / Skill 引用…（Enter 发送，Shift+Enter 换行）'
        "
        class="max-h-40 w-full resize-none bg-transparent px-2 py-1 text-sm text-slate-100 placeholder-slate-500 outline-none disabled:cursor-not-allowed disabled:opacity-50"
        @keydown="handleKeydown"
      />

      <div class="flex items-center justify-between border-t border-slate-800/80 pt-2">
        <span class="px-2 text-[11px] text-slate-500">
          Powered by <span class="text-cyan-300/90">Pydantic AI</span> ·
          <span class="text-violet-300/90">Harness Coder</span>
        </span>

        <div class="flex items-center gap-2">
          <button
            v-if="isStreaming"
            type="button"
            class="flex items-center gap-1.5 rounded-xl border border-rose-500/50 bg-rose-500/20 px-3 py-1.5 text-xs font-medium text-rose-200 transition hover:bg-rose-500/35"
            @click="emit('stop')"
          >
            <Square class="h-3.5 w-3.5 fill-current" />
            停止生成
          </button>

          <button
            v-else
            type="button"
            :disabled="!inputText.trim() || hasPendingApproval"
            class="btn-aurora flex items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs"
            @click="handleSend"
          >
            <span>发送指令</span>
            <ArrowUp class="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
