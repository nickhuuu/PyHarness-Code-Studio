<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { apiClient } from '@/api/client'
import ChatComposer from '@/components/ChatComposer.vue'
import DemoOverlay from '@/components/demo/DemoOverlay.vue'
import DiffViewerModal from '@/components/DiffViewerModal.vue'
import FileViewerModal from '@/components/FileViewerModal.vue'
import MessageTimeline from '@/components/MessageTimeline.vue'
import SettingsModal from '@/components/SettingsModal.vue'
import SidebarNav from '@/components/SidebarNav.vue'
import SkillsManager from '@/components/SkillsManager.vue'
import SubagentModal from '@/components/SubagentModal.vue'
import TopControlBar from '@/components/TopControlBar.vue'
import { useChatSession } from '@/composables/useChatSession'
import { useSkills } from '@/composables/useSkills'
import { useWorkspace } from '@/composables/useWorkspace'
import { DEMO_MODE, DEMO_SESSION_KEY, GITHUB_REPO_URL } from '@/utils/demo'
import type {
  ExecutionMode,
  SettingsStatus,
  SubagentDescriptor,
  ThinkingEffort,
} from '@/types/protocol'

const activeView = ref<'chat' | 'skills'>('chat')
const settings = ref<SettingsStatus | null>(null)
const showSettingsModal = ref(false)
const showSubagentModal = ref(false)
const editingSubagent = ref<SubagentDescriptor | null>(null)
const busyWorkspace = ref(false)
const prefillPrompt = ref('')
const bannerNotice = ref<string | null>(null)
const initError = ref<string | null>(null)

const workspace = useWorkspace()
const skills = useSkills()
const chat = useChatSession(() => {
  void workspace.refreshTree()
  void workspace.refreshChanges()
})

// P0 一致性保护：任务流式执行中或存在挂起审批时锁定工作区切换与重置
const workspaceLocked = computed(
  () => chat.isStreaming.value || chat.pendingApprovals.value.length > 0,
)

function flashNotice(text: string) {
  bannerNotice.value = text
  setTimeout(() => {
    if (bannerNotice.value === text) bannerNotice.value = null
  }, 3200)
}

async function bootstrap() {
  initError.value = null
  try {
    settings.value = await apiClient.getSettings()
    await Promise.all([
      chat.loadSessions(settings.value.default_model),
      workspace.refreshTree(),
      workspace.refreshChanges(),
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

async function handleSwitchWorkspace(payload: { preset_id?: string; custom_path?: string }) {
  busyWorkspace.value = true
  initError.value = null
  try {
    settings.value = await apiClient.switchWorkspace(payload)
    await Promise.all([
      workspace.refreshTree(),
      workspace.refreshChanges(),
      skills.refreshSkills(true),
    ])
    flashNotice(`已切换工作区至 ${settings.value.workspace_name}，Workspace Skills 与 Subagents 已同步`)
  } catch (err) {
    initError.value = (err as Error).message
  } finally {
    busyWorkspace.value = false
  }
}

async function handleResetWorkspace() {
  busyWorkspace.value = true
  initError.value = null
  try {
    await apiClient.resetWorkspace()
    await Promise.all([workspace.refreshTree(), workspace.refreshChanges(), skills.refreshSkills()])
    flashNotice(`已将演示工作区 ${settings.value?.workspace_name ?? ''} 重置为初始状态`)
  } catch (err) {
    initError.value = (err as Error).message
  } finally {
    busyWorkspace.value = false
  }
}

async function handleRevertSingle(path: string) {
  initError.value = null
  try {
    const reverted = await workspace.revertSingleFile(path)
    if (reverted.length > 0) {
      flashNotice(`已安全回滚文件 ${reverted[0]}（原有未提交修改已保留）`)
    }
  } catch (err) {
    initError.value = (err as Error).message
  }
}

async function handleRevertAllAgent() {
  initError.value = null
  try {
    const reverted = await workspace.revertAgentChanges()
    flashNotice(
      reverted.length > 0
        ? `已安全回滚 ${reverted.length} 个 Agent 修改的文件：${reverted.join(', ')}`
        : '当前没有可回滚的 Agent 修改',
    )
  } catch (err) {
    initError.value = (err as Error).message
  }
}

function handleDelegateSubagent(agentName: string) {
  prefillPrompt.value = `请通过 delegate_task 委派子 Agent @${agentName} 执行以下任务：`
  activeView.value = 'chat'
}

function handleUseSkillInChat(skillName: string) {
  prefillPrompt.value = `请先加载并严格遵循 Skill「${skillName}」（如有附属脚本或参考模板请一并使用），帮我处理当前工作区任务：`
  activeView.value = 'chat'
}

function openCreateSubagent() {
  editingSubagent.value = null
  showSubagentModal.value = true
}

function openEditSubagent(agent: SubagentDescriptor) {
  editingSubagent.value = agent
  showSubagentModal.value = true
}

async function handleCreateSubagent(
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
) {
  try {
    await apiClient.createSubagent(scope, payload)
    settings.value = await apiClient.getSettings()
    flashNotice(`已创建自定义 Subagent @${payload.name}`)
  } catch (err) {
    initError.value = (err as Error).message
  }
}

async function handleUpdateSubagent(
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
) {
  try {
    await apiClient.updateSubagent(scope, name, payload)
    settings.value = await apiClient.getSettings()
    flashNotice(`已更新 Subagent @${name} 配置，下一轮对话即时生效`)
  } catch (err) {
    initError.value = (err as Error).message
  }
}

async function handleDeleteSubagent(scope: 'global' | 'workspace', name: string) {
  try {
    await apiClient.deleteSubagent(scope, name)
    settings.value = await apiClient.getSettings()
    flashNotice(`已删除 Subagent @${name}`)
  } catch (err) {
    initError.value = (err as Error).message
  }
}

onMounted(() => {
  void bootstrap()
})
</script>

<template>
  <div class="flex h-screen w-screen flex-col overflow-hidden bg-[#060812] text-slate-100">
    <!-- GitHub Pages 纯前端预览横幅与首次进入提示弹窗 -->
    <DemoOverlay
      :enabled="DEMO_MODE"
      :github-url="GITHUB_REPO_URL"
      :session-key="DEMO_SESSION_KEY"
    />

    <div class="aurora-canvas flex min-h-0 flex-1 overflow-hidden text-slate-100">
      <!-- 左侧导航栏 -->
    <SidebarNav
      v-model:active-view="activeView"
      :sessions="chat.sessions.value"
      :active-session-id="chat.activeSession.value?.id ?? null"
      :workspace-tree="workspace.tree.value"
      :workspace-name="settings?.workspace_name ?? 'demo-workspace'"
      :workspace-dir="settings?.workspace_dir ?? ''"
      :workspace-presets="settings?.workspace_presets ?? []"
      :workspace-resettable="settings?.workspace_resettable ?? false"
      :workspace-locked="workspaceLocked"
      :git-changes="workspace.changes.value"
      :agent-modified-count="workspace.agentModifiedCount.value"
      :subagents="settings?.subagents ?? []"
      :skill-count="skills.skills.value.length"
      :busy-workspace="busyWorkspace"
      :reverting="workspace.reverting.value"
      @create-session="handleCreateSession"
      @select-session="chat.selectSession"
      @delete-session="(id) => chat.deleteSession(id, settings?.default_model ?? 'deepseek-chat')"
      @open-file="workspace.openFile"
      @refresh-tree="workspace.refreshTree"
      @switch-workspace-preset="(presetId) => handleSwitchWorkspace({ preset_id: presetId })"
      @switch-workspace-custom="(customPath) => handleSwitchWorkspace({ custom_path: customPath })"
      @reset-workspace="handleResetWorkspace"
      @refresh-changes="workspace.refreshChanges"
      @open-change-diff="workspace.openChangeDiff"
      @revert-single-change="handleRevertSingle"
      @revert-all-agent-changes="handleRevertAllAgent"
      @delegate-subagent="handleDelegateSubagent"
      @edit-subagent="openEditSubagent"
      @create-subagent="openCreateSubagent"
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

      <!-- 后端连接异常或操作反馈横幅 -->
      <div
        v-if="initError"
        class="border-b border-rose-500/40 bg-rose-950/60 px-5 py-2 text-xs text-rose-200"
      >
        {{ initError }}
      </div>
      <div
        v-else-if="bannerNotice"
        class="border-b border-emerald-500/35 bg-emerald-950/45 px-5 py-2 text-xs text-emerald-200"
      >
        {{ bannerNotice }}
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
          :workspace-name="settings?.workspace_name"
          :prefill-text="prefillPrompt"
          @consumed-prefill="prefillPrompt = ''"
          @send="chat.sendMessage"
          @stop="chat.stopStreaming"
          @open-settings="showSettingsModal = true"
        />
      </template>

      <!-- 主内容区：多文件 Skills 技能包管理视图 -->
      <SkillsManager
        v-else
        v-model:draft-content="skills.draftContent.value"
        :workspace-skills="skills.workspaceSkills.value"
        :global-skills="skills.globalSkills.value"
        :selected-skill="skills.selectedSkill.value"
        :active-file-path="skills.activeFilePath.value"
        :active-file-language="skills.activeFileLanguage.value"
        :is-dirty="skills.isDirty.value"
        :saving="skills.saving.value"
        :error="skills.error.value"
        :save-notice="skills.saveSuccessNotice.value"
        @select="skills.selectSkill"
        @select-file="skills.selectSkillFile"
        @save="skills.saveCurrentSkill"
        @create="skills.createSkill"
        @create-extra-file="skills.createExtraFile"
        @delete-extra-file="skills.deleteExtraFile"
        @delete="skills.deleteCurrentSkill"
        @use-in-chat="handleUseSkillInChat"
      />
    </main>

    <!-- 演示工作区文件预览弹窗 -->
    <FileViewerModal :file="workspace.previewFile.value" @close="workspace.closePreview" />

    <!-- Git 变更文件级 Unified Diff 审查与安全回滚弹窗 -->
    <DiffViewerModal
      :diff-data="workspace.activeDiff.value"
      :reverting="workspace.reverting.value"
      :locked="workspaceLocked"
      @close="workspace.closeChangeDiff"
      @revert="handleRevertSingle"
    />

    <!-- API 设置弹窗 -->
    <SettingsModal
      :visible="showSettingsModal"
      :settings="settings"
      @close="showSettingsModal = false"
      @save="handleSaveSettings"
    />

    <!-- Subagent 新建与配置弹窗 -->
    <SubagentModal
      :visible="showSubagentModal"
      :editing="editingSubagent"
      @close="showSubagentModal = false"
      @create="handleCreateSubagent"
      @update="handleUpdateSubagent"
      @delete="handleDeleteSubagent"
    />
    </div>
  </div>
</template>
