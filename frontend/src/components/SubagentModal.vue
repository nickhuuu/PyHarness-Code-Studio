<script setup lang="ts">
import { ref, watch } from 'vue'
import { Bot, Save, Trash2, X } from 'lucide-vue-next'
import type { SubagentDescriptor } from '@/types/protocol'

/**
 * Subagent 新建与可视化配置弹窗：
 * 支持编辑 System Prompt、工具权限（只读 / 可读写）、启停状态以及删除自定义 Subagent。
 */
const props = defineProps<{
  visible: boolean
  editing: SubagentDescriptor | null
}>()

const emit = defineEmits<{
  close: []
  create: [
    scope: 'global' | 'workspace',
    payload: {
      name: string
      title: string
      role: string
      description: string
      readonly: boolean
      enabled: boolean
      instructions: string
    },
  ]
  update: [
    scope: 'global' | 'workspace' | 'builtin',
    name: string,
    payload: {
      title?: string
      role?: string
      description?: string
      readonly?: boolean
      enabled?: boolean
      instructions?: string
    },
  ]
  delete: [scope: 'global' | 'workspace', name: string]
}>()

const scope = ref<'global' | 'workspace'>('workspace')
const name = ref('')
const title = ref('')
const role = ref('专项协作子助手')
const description = ref('')
const readonly = ref(true)
const enabled = ref(true)
const instructions = ref('')

watch(
  () => [props.visible, props.editing] as const,
  ([open, target]) => {
    if (!open) return
    if (target) {
      scope.value = target.scope === 'workspace' ? 'workspace' : 'global'
      name.value = target.name
      title.value = target.title
      role.value = target.role
      description.value = target.description
      readonly.value = target.readonly
      enabled.value = target.enabled
      instructions.value = target.instructions
    } else {
      scope.value = 'workspace'
      name.value = ''
      title.value = ''
      role.value = '专项协作子助手'
      description.value = ''
      readonly.value = true
      enabled.value = true
      instructions.value = '你是专业协作子助手，请结合当前工作区源码高质量完成主 Agent 委派的子任务。'
    }
  },
)

function handleSubmit() {
  if (props.editing) {
    emit('update', props.editing.scope, props.editing.name, {
      title: title.value.trim(),
      role: role.value.trim(),
      description: description.value.trim(),
      readonly: readonly.value,
      enabled: enabled.value,
      instructions: instructions.value.trim(),
    })
  } else {
    if (!name.value.trim() || !title.value.trim() || !description.value.trim()) return
    emit('create', scope.value, {
      name: name.value.trim().toLowerCase(),
      title: title.value.trim(),
      role: role.value.trim() || '专项协作子助手',
      description: description.value.trim(),
      readonly: readonly.value,
      enabled: enabled.value,
      instructions: instructions.value.trim(),
    })
  }
  emit('close')
}

function handleDelete() {
  if (!props.editing || props.editing.scope === 'builtin') return
  emit('delete', props.editing.scope, props.editing.name)
  emit('close')
}
</script>

<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
    @click.self="emit('close')"
  >
    <div class="neon-border w-full max-w-xl p-5">
      <div class="mb-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <Bot class="h-4 w-4 text-fuchsia-400" />
          <h3 class="text-aurora text-base font-bold">
            {{ editing ? `配置 Subagent · @${editing.name}` : '新建自定义 Subagent' }}
          </h3>
        </div>
        <button
          type="button"
          class="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          @click="emit('close')"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <div class="space-y-3 text-xs">
        <div v-if="!editing" class="grid grid-cols-2 gap-3">
          <div>
            <label class="mb-1 block text-slate-300">保存位置</label>
            <select
              v-model="scope"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-fuchsia-400"
            >
              <option value="workspace">当前 Workspace（.agents/agents/）</option>
              <option value="global">全局共享（agents/）</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-slate-300">标识名（小写英文）</label>
            <input
              v-model="name"
              type="text"
              placeholder="例如：perf-auditor"
              class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-fuchsia-400"
            />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="mb-1 block text-slate-300">显示标题</label>
            <input
              v-model="title"
              :disabled="editing?.scope === 'builtin'"
              type="text"
              placeholder="例如：性能分析专家"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-fuchsia-400 disabled:opacity-50"
            />
          </div>
          <div>
            <label class="mb-1 block text-slate-300">角色定位</label>
            <input
              v-model="role"
              :disabled="editing?.scope === 'builtin'"
              type="text"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-fuchsia-400 disabled:opacity-50"
            />
          </div>
        </div>

        <div>
          <label class="mb-1 block text-slate-300">职责描述（主 Agent 据此决定何时委派）</label>
          <input
            v-model="description"
            :disabled="editing?.scope === 'builtin'"
            type="text"
            class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-fuchsia-400 disabled:opacity-50"
          />
        </div>

        <div class="flex flex-wrap items-center gap-6 rounded-xl border border-slate-800 bg-slate-950/70 px-3.5 py-2.5">
          <label class="flex cursor-pointer items-center gap-2">
            <input v-model="enabled" type="checkbox" class="accent-fuchsia-500" />
            <span class="text-slate-200">启用该 Subagent</span>
          </label>
          <label class="flex cursor-pointer items-center gap-2">
            <input
              v-model="readonly"
              :disabled="editing?.scope === 'builtin'"
              type="checkbox"
              class="accent-cyan-500"
            />
            <span class="text-slate-200">仅允许只读文件工具（勾选为只读，取消则可读写且遵循审批模式）</span>
          </label>
        </div>

        <div>
          <label class="mb-1 block text-slate-300">System Prompt（Markdown 指令）</label>
          <textarea
            v-model="instructions"
            :disabled="editing?.scope === 'builtin'"
            rows="6"
            class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-slate-100 outline-none focus:border-fuchsia-400 disabled:opacity-50"
          />
        </div>
      </div>

      <div class="mt-5 flex items-center justify-between">
        <button
          v-if="editing && editing.scope !== 'builtin'"
          type="button"
          class="flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300 hover:bg-rose-500/25"
          @click="handleDelete"
        >
          <Trash2 class="h-3.5 w-3.5" />
          删除
        </button>
        <div v-else />

        <div class="flex gap-2">
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-3.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            @click="emit('close')"
          >
            取消
          </button>
          <button
            type="button"
            class="btn-aurora flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs"
            @click="handleSubmit"
          >
            <Save class="h-3.5 w-3.5" />
            保存生效
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
