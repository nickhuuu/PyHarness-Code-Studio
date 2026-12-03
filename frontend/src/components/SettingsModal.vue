<script setup lang="ts">
import { ref, watch } from 'vue'
import { KeyRound, Save, X } from 'lucide-vue-next'
import type { SettingsStatus } from '@/types/protocol'

/**
 * DeepSeek / OpenAI 兼容 API 运行期设置弹窗。
 */
const props = defineProps<{
  visible: boolean
  settings: SettingsStatus | null
}>()

const emit = defineEmits<{
  close: []
  save: [payload: { deepseek_api_key?: string; deepseek_base_url?: string; default_model?: string }]
}>()

const apiKey = ref('')
const baseUrl = ref('')
const defaultModel = ref('')

watch(
  () => props.visible,
  (open) => {
    if (open && props.settings) {
      apiKey.value = ''
      baseUrl.value = props.settings.base_url
      defaultModel.value = props.settings.default_model
    }
  },
)

function handleSubmit() {
  emit('save', {
    deepseek_api_key: apiKey.value.trim() || undefined,
    deepseek_base_url: baseUrl.value.trim() || undefined,
    default_model: defaultModel.value.trim() || undefined,
  })
  emit('close')
}
</script>

<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
    @click.self="emit('close')"
  >
    <div class="neon-border w-full max-w-lg p-5">
      <div class="mb-4 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <KeyRound class="h-4 w-4 text-cyan-400" />
          <h3 class="text-aurora text-base font-bold">API 与运行环境配置</h3>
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
        <div class="rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-[11px] text-slate-400">
          <div>
            当前状态：
            <span
              class="font-semibold"
              :class="settings?.api_key_configured ? 'text-emerald-300' : 'text-amber-300'"
            >
              {{
                settings?.api_key_configured
                  ? `已配置（${settings.api_key_masked}）`
                  : '未配置密钥'
              }}
            </span>
          </div>
          <div class="font-mono-code mt-1 truncate">演示目录：{{ settings?.workspace_dir }}</div>
          <div class="font-mono-code mt-0.5 truncate">全局 Skills：{{ settings?.global_skills_dir }}</div>
        </div>

        <div>
          <label class="mb-1 block text-slate-300">
            DeepSeek API Key（或兼容接口密钥，留空表示保持当前配置）
          </label>
          <input
            v-model="apiKey"
            type="password"
            placeholder="sk-..."
            class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
          />
          <p class="mt-1 text-[10px] text-slate-500">
            此处填写仅保存在当前后端进程内存中，不会写入代码仓库；推荐长期使用根目录 <code>.env</code> 配置。
          </p>
        </div>

        <div>
          <label class="mb-1 block text-slate-300">API Base URL</label>
          <input
            v-model="baseUrl"
            type="text"
            placeholder="https://api.deepseek.com"
            class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
          />
        </div>

        <div>
          <label class="mb-1 block text-slate-300">默认模型标识</label>
          <input
            v-model="defaultModel"
            type="text"
            placeholder="deepseek-chat / deepseek-reasoner"
            class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
          />
        </div>
      </div>

      <div class="mt-5 flex justify-end gap-2">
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
          应用配置
        </button>
      </div>
    </div>
  </div>
</template>
