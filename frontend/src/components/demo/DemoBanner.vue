<script setup lang="ts">
import { computed } from 'vue'
import s from './DemoBanner.module.css'

export interface DemoQuickLink {
  href: string
  label: string
}

const props = withDefaults(
  defineProps<{
    enabled?: boolean
    githubUrl: string
    quickLinks?: DemoQuickLink[]
    currentPath?: string
    badgeLabel?: string
    noticeText?: string
    githubLabel?: string
    quickLinksLabel?: string
  }>(),
  {
    enabled: true,
    quickLinks: () => [],
    currentPath: '',
    badgeLabel: '预览模式',
    noticeText: '预览模式：后端未开启，部分功能不可用 ·',
    githubLabel: '查看完整版',
    quickLinksLabel: '点击按钮快速体验：',
  },
)

const emit = defineEmits<{
  openNotice: []
}>()

const hasQuickLinks = computed(() => Boolean(props.quickLinks && props.quickLinks.length > 0))
</script>

<template>
  <div v-if="enabled" :class="s.banner" role="region" aria-label="预览模式提示">
    <div :class="[s.inner, hasQuickLinks ? s.innerSplit : s.innerCentered]">
      <div :class="s.leftGroup">
        <button
          type="button"
          title="查看预览模式说明"
          :class="s.badgeBtn"
          @click="emit('openNotice')"
        >
          <span aria-hidden="true">⚠</span>
          {{ badgeLabel }}
        </button>
        <span :class="s.noticeText">{{ noticeText }}</span>
        <a :href="githubUrl" target="_blank" rel="noreferrer" :class="s.githubLink">
          {{ githubLabel }}
        </a>
      </div>

      <div v-if="hasQuickLinks" :class="s.quickGroup">
        <span :class="s.quickLabel">{{ quickLinksLabel }}</span>
        <a
          v-for="item in quickLinks"
          :key="item.href"
          :href="item.href"
          :class="[
            s.quickBtn,
            currentPath === item.href || currentPath === `${item.href}/` ? s.quickBtnActive : '',
          ]"
        >
          {{ item.label }}
        </a>
      </div>
    </div>
  </div>
</template>
