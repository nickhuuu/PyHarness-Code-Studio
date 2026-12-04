<script setup lang="ts">
import { ref } from 'vue'
import DemoBanner, { type DemoQuickLink } from './DemoBanner.vue'
import DemoNoticeModal from './DemoNoticeModal.vue'

/**
 * 开箱即用的组合组件：顶部黄色告警栏 + 首次进入施工风弹窗。
 * 点击顶部「⚠ 预览模式」标签可随时重新唤起弹窗。
 */
withDefaults(
  defineProps<{
    enabled?: boolean
    githubUrl: string
    sessionKey?: string
    quickLinks?: DemoQuickLink[]
    currentPath?: string
  }>(),
  {
    enabled: true,
    sessionKey: 'demo_notice_seen_v1',
    quickLinks: () => [],
    currentPath: '',
  },
)

const forceOpen = ref(false)
</script>

<template>
  <template v-if="enabled">
    <DemoBanner
      :enabled="enabled"
      :github-url="githubUrl"
      :quick-links="quickLinks"
      :current-path="currentPath"
      @open-notice="forceOpen = true"
    />
    <DemoNoticeModal
      :enabled="enabled"
      :github-url="githubUrl"
      :session-key="sessionKey"
      :force-open="forceOpen"
      @force-close="forceOpen = false"
    />
  </template>
</template>
