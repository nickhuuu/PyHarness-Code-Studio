<script setup lang="ts">
import { FileCode2, X } from 'lucide-vue-next'
import type { WorkspaceFileContent } from '@/types/protocol'
import { highlightCode } from '@/utils/markdown'

/**
 * 演示工作区文件只读高亮预览弹窗。
 */
defineProps<{
  file: WorkspaceFileContent | null
}>()

const emit = defineEmits<{
  close: []
}>()
</script>

<template>
  <div
    v-if="file"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
    @click.self="emit('close')"
  >
    <div class="neon-border flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden">
      <div
        class="flex items-center justify-between border-b border-slate-800/90 bg-slate-900/90 px-4 py-3"
      >
        <div class="flex items-center gap-2">
          <FileCode2 class="h-4 w-4 text-cyan-400" />
          <span class="font-mono-code text-xs font-semibold text-slate-100">{{ file.path }}</span>
          <span class="rounded bg-violet-500/20 px-1.5 py-0.5 text-[10px] text-violet-200">
            {{ file.language }} · {{ file.size }} B
          </span>
        </div>

        <button
          type="button"
          class="rounded-lg p-1 text-slate-400 transition hover:bg-slate-800 hover:text-white"
          @click="emit('close')"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <pre
        class="hljs font-mono-code min-h-0 flex-1 overflow-auto bg-[#070a15] p-4 text-xs leading-relaxed"
      ><code v-html="highlightCode(file.content, file.language)" /></pre>
    </div>
  </div>
</template>
