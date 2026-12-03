<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiClient } from '@/api/client'
import ChatComposer from '@/components/ChatComposer.vue'
import FileViewerModal from '@/components/FileViewerModal.vue'
import MessageTimeline from '@/components/MessageTimeline.vue'
import SettingsModal from '@/components/SettingsModal.vue'
import SidebarNav from '@/components/SidebarNav.vue'
import SkillsManager from '@/components/SkillsManager.vue'
import TopControlBar from '@/components/TopControlBar.vue'
import { useChatSession } from '@/composables/useChatSession'
import { useSkills } from '@/composables/useSkills'
import { useWorkspace } from '@/composables/useWorkspace'
import type { ExecutionMode, SettingsStatus, ThinkingEffort } from '@/types/protocol'

const activeView = ref<'chat' | 'skills'>('chat')
const settings = ref<SettingsStatus | null>(null)
const showSettingsModal = ref(false)
const initError = ref<string | null>(null)

const workspace = useWorkspace()
const skills = useSkills()
const chat = useChatSession(() => {
  void workspace.refreshTree()
})

async function bootstrap() {
  initError.value = null
  try {
    settings.value = await apiClient.getSettings()
    await Promise.all([
      chat.loadSessions(settings.value.default_model),
      workspace.refreshTree(),
      skills.refreshSkills(),
    ])
  } catch (err) {
    initError.value = `无法连接后端服务（请确认 uvicorn 已启动在 8000 端口）：${(err as Error).message}`
  }
}

async function handleCreateSession() {
  const defaultModel = settings.value?.default_model ?? 'deepseek-chat'
  const mode: ExecutionMode = chat.activeSession.value?.execution_mode ?? 'approve_edits'
  const effort: ThinkingEffort = chat.activeSession.value?.thinking_effort ?? 'medium'
  await chat.createNewSession(defaultModel, mode, effort)
  activeView.value = 'chat'
}

async function handleSaveSettings(payload: {
  deepseek_api_key?: string
  deepseek_base_url?: string
  default_model?: string
}) {
  settings.value = await apiClient.updateSettings(payload)
  if (payload.default_model && chat.activeSession.value) {
    await chat.updateSessionConfig({ model: payload.default_model })
  }
}

onMounted(() => {
  void bootstrap()
})
</script>

<template>
  <div class="aurora-canvas flex h-screen w-screen overflow-hidden text-slate-100">
    <!-- 左侧导航栏 -->
    <SidebarNav
      v-model:active-view="activeView"
      :sessions="chat.sessions.value"
      :active-session-id="chat.activeSession.value?.id ?? null"
      :workspace-tree="workspace.tree.value"
      :subagents="settings?.subagents ?? []"
      :skill-count="skills.skills.value.length"
      @create-session="handleCreateSession"
      @select-session="chat.selectSession"
      @delete-session="(id) => chat.deleteSession(id, settings?.default_model ?? 'deepseek-chat')"
      @open-file="workspace.openFile"
      @refresh-tree="workspace.refreshTree"
    />

    <!-- 右侧主工作区 -->
    <main class="flex min-w-0 flex-1 flex-col overflow-hidden">
      <TopControlBar
        :execution-mode="chat.activeSession.value?.execution_mode ?? 'approve_edits'"
        :thinking-effort="chat.activeSession.value?.thinking_effort ?? 'medium'"
        :model="chat.activeSession.value?.model ?? settings?.default_model ?? 'deepseek-chat'"
        :settings="settings"
        :disabled="chat.isStreaming.value"
        @change-mode="(m) => chat.updateSessionConfig({ execution_mode: m })"
        @change-thinking="(t) => chat.updateSessionConfig({ thinking_effort: t })"
        @change-model="(model) => chat.updateSessionConfig({ model })"
        @open-settings="showSettingsModal = true"
      />

      <!-- 后端连接异常横幅 -->
      <div
        v-if="initError"
        class="border-b border-rose-500/40 bg-rose-950/60 px-5 py-2.5 text-xs text-rose-200"
      >
        {{ initError }}
      </div>

      <!-- 主内容区：对话工作台 -->
      <template v-if="activeView === 'chat'">
        <MessageTimeline
          :messages="chat.activeSession.value?.messages ?? []"
          :pending-approvals="chat.pendingApprovals.value"
          :is-streaming="chat.isStreaming.value"
          :stream-error="chat.streamError.value"
          @submit-approvals="chat.submitApprovals"
        />

        <ChatComposer
          :is-streaming="chat.isStreaming.value"
          :has-pending-approval="chat.pendingApprovals.value.length > 0"
          :api-key-configured="settings?.api_key_configured ?? true"
          @send="chat.sendMessage"
          @stop="chat.stopStreaming"
          @open-settings="showSettingsModal = true"
        />
      </template>

      <!-- 主内容区：Skills 管理视图 -->
      <SkillsManager
        v-else
        v-model:draft-content="skills.draftContent.value"
        :workspace-skills="skills.workspaceSkills.value"
        :global-skills="skills.globalSkills.value"
        :selected-skill="skills.selectedSkill.value"
        :is-dirty="skills.isDirty.value"
        :saving="skills.saving.value"
        :error="skills.error.value"
        :save-notice="skills.saveSuccessNotice.value"
        @select="skills.selectSkill"
        @save="skills.saveCurrentSkill"
        @create="skills.createSkill"
        @delete="skills.deleteCurrentSkill"
      />
    </main>

    <!-- 演示工作区文件预览弹窗 -->
    <FileViewerModal :file="workspace.previewFile.value" @close="workspace.closePreview" />

    <!-- API 设置弹窗 -->
    <SettingsModal
      :visible="showSettingsModal"
      :settings="settings"
      @close="showSettingsModal = false"
      @save="handleSaveSettings"
    />
  </div>
</template>
