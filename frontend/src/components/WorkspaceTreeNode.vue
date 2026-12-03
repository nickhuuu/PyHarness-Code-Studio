<script setup lang="ts">
import { ref } from 'vue'
import { ChevronDown, ChevronRight, FileCode2, Folder, FolderOpen } from 'lucide-vue-next'
import type { WorkspaceNode } from '@/types/protocol'

/**
 * 递归工作区文件树节点组件。
 */
defineProps<{
  node: WorkspaceNode
  depth?: number
}>()

const emit = defineEmits<{
  openFile: [path: string]
}>()

const expanded = ref(true)
</script>

<template>
  <div>
    <button
      v-if="node.kind === 'directory'"
      type="button"
      class="flex w-full items-center gap-1.5 rounded-lg px-2 py-1 text-left text-xs text-slate-300 transition hover:bg-violet-500/15 hover:text-cyan-200"
      :style="{ paddingLeft: `${(depth ?? 0) * 12 + 8}px` }"
      @click="expanded = !expanded"
    >
      <component :is="expanded ? ChevronDown : ChevronRight" class="h-3.5 w-3.5 text-slate-500" />
      <component :is="expanded ? FolderOpen : Folder" class="h-3.5 w-3.5 text-violet-400" />
      <span class="truncate">{{ node.name }}</span>
    </button>

    <button
      v-else
      type="button"
      class="font-mono-code flex w-full items-center gap-1.5 rounded-lg px-2 py-1 text-left text-[11px] text-slate-300 transition hover:bg-cyan-500/15 hover:text-cyan-200"
      :style="{ paddingLeft: `${(depth ?? 0) * 12 + 22}px` }"
      @click="emit('openFile', node.path)"
    >
      <FileCode2 class="h-3.5 w-3.5 shrink-0 text-cyan-400/80" />
      <span class="truncate">{{ node.name }}</span>
    </button>

    <div v-if="node.kind === 'directory' && expanded">
      <WorkspaceTreeNode
        v-for="child in node.children"
        :key="child.path"
        :node="child"
        :depth="(depth ?? 0) + 1"
        @open-file="emit('openFile', $event)"
      />
    </div>
  </div>
</template>
