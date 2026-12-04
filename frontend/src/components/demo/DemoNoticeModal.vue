<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import s from './DemoNoticeModal.module.css'

const props = withDefaults(
  defineProps<{
    enabled?: boolean
    githubUrl: string
    sessionKey?: string
    forceOpen?: boolean
    title?: string
    subtitle?: string
    wipTag?: string
    description?: string
    deployHint?: string
    warnText?: string
    starHint?: string
    githubLabel?: string
    confirmLabel?: string
  }>(),
  {
    enabled: true,
    sessionKey: 'demo_notice_seen_v1',
    forceOpen: false,
    title: '功能预览模式',
    subtitle: 'CAUTION // FRONTEND INTERACTION ONLY',
    wipTag: 'UNDER CONSTRUCTION · PREVIEW',
    description: '当前仅展示前端交互，后端算力服务尚未开启，部分功能可能不可用。',
    deployHint: '完整版部署请见 GitHub。',
    warnText: '预览效果不代表最终品质！',
    starHint: '如果认可我们的项目，欢迎前往 GitHub 主页点亮 Star ⭐',
    githubLabel: '查看 GitHub 完整版',
    confirmLabel: '我知道了',
  },
)

const emit = defineEmits<{
  forceClose: []
}>()

const open = ref(false)
const visible = computed(() => props.enabled && (open.value || props.forceOpen))

function close() {
  open.value = false
  emit('forceClose')
  try {
    sessionStorage.setItem(props.sessionKey, '1')
  } catch {
    /* ignore */
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    close()
  }
}

let prevOverflow = ''

function lockScroll() {
  prevOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  window.addEventListener('keydown', handleKeydown)
}

function unlockScroll() {
  document.body.style.overflow = prevOverflow
  window.removeEventListener('keydown', handleKeydown)
}

onMounted(() => {
  if (!props.enabled) return
  try {
    if (!sessionStorage.getItem(props.sessionKey)) {
      open.value = true
    }
  } catch {
    open.value = true
  }
})

watch(
  visible,
  (isVisible, wasVisible) => {
    if (isVisible && !wasVisible) {
      lockScroll()
    } else if (!isVisible && wasVisible) {
      unlockScroll()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (visible.value) {
    unlockScroll()
  }
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="visible"
      :class="s.backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="demo-notice-title"
      @click="close"
    >
      <div :class="s.modal" @click.stop>
        <div :class="s.hazardStripe" aria-hidden="true" />

        <div :class="s.header">
          <div :class="s.rivetRow" aria-hidden="true">
            <span :class="s.rivet" />
            <span :class="s.wipTag">
              <span :class="s.wipDot" />
              {{ wipTag }}
            </span>
            <span :class="s.rivet" />
          </div>

          <div :class="s.ledBoard">
            <span :class="s.warnBadge" aria-hidden="true">
              <svg
                viewBox="0 0 24 24"
                :class="s.warnIcon"
                fill="none"
                stroke="currentColor"
                stroke-width="2.4"
              >
                <path
                  d="M12 3.2 21.5 19.5a1 1 0 0 1-.86 1.5H3.36a1 1 0 0 1-.86-1.5L12 3.2Z"
                  stroke-linejoin="round"
                />
                <path d="M12 9.5v4.8" stroke-linecap="round" />
                <circle cx="12" cy="17.2" r="1.15" fill="currentColor" stroke="none" />
              </svg>
            </span>
            <div :class="s.ledTitleWrap">
              <h2 id="demo-notice-title" :class="s.ledTitle">
                {{ title }}
              </h2>
              <div :class="s.ledSub">{{ subtitle }}</div>
            </div>
          </div>
        </div>

        <div :class="s.body">
          <p :class="s.message">{{ description }}</p>
          <p v-if="deployHint" :class="s.message">{{ deployHint }}</p>
          <p v-if="warnText" :class="s.messageWarn">{{ warnText }}</p>

          <p v-if="starHint" :class="s.starHint">{{ starHint }}</p>

          <div :class="s.actions">
            <a :href="githubUrl" target="_blank" rel="noreferrer" :class="s.btnGithub">
              {{ githubLabel }}
            </a>
            <button type="button" :class="s.btnPrimary" @click="close">
              {{ confirmLabel }}
            </button>
          </div>
        </div>

        <div :class="s.hazardStripe" aria-hidden="true" />
      </div>
    </div>
  </Teleport>
</template>
