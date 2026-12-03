<script setup lang="ts">
import { computed, ref } from 'vue'
import { Brain, ChevronDown, ChevronRight, Sparkles } from 'lucide-vue-next'

/**
 * 思考过程可折叠展示组件：以霓虹紫极光边框区分推理链与最终回复。
 */
const props = defineProps<{
  content: string
  durationMs: number
  isLive?: boolean
}>()

const expanded = ref(props.isLive ?? false)

const durationLabel = computed(() => {
  if (!props.durationMs) return ''
  return props.durationMs >= 1000
    ? `${(props.durationMs / 1000).toFixed(1)}s`
    : `${props.durationMs}ms`
})
</script>

<template>
  <div
    v-if="content"
    class="mb-3 overflow-hidden rounded-xl border border-violet-500/30 bg-violet-950/25 shadow-[0_0_24px_-12px_rgba(168,85,247,0.45)]"
  >
    <button
      type="button"
      class="flex w-full items-center justify-between px-3.5 py-2 text-left text-xs transition hover:bg-violet-500/10"
      @click="expanded = !expanded"
    >
      <div class="flex items-center gap-2">
        <span
          class="flex h-5 w-5 items-center justify-center rounded-md bg-gradient-to-br from-violet-500/30 to-fuchsia-500/30 text-violet-300"
        >
          <Sparkles v-if="isLive" class="h-3.5 w-3.5 animate-pulse" />
          <Brain v-else class="h-3.5 w-3.5" />
        </span>
        <span class="font-medium text-violet-200">
          {{ isLive ? '深度思考中…' : '思考过程' }}
        </span>
        <span
          v-if="durationLabel"
          class="font-mono-code rounded-full bg-violet-500/15 px-2 py-0.5 text-[10px] text-violet-300"
        >
          {{ durationLabel }}
        </span>
      </div>
      <component
        :is="expanded ? ChevronDown : ChevronRight"
        class="h-4 w-4 text-violet-300/80"
      />
    </button>

    <div
      v-if="expanded"
      class="font-mono-code max-h-64 overflow-y-auto border-t border-violet-500/20 px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-wrap text-violet-100/80"
    >
      {{ content }}
    </div>
  </div>
</template>
