import { computed, ref } from 'vue'
import { apiClient } from '@/api/client'
import type { SkillDetail, SkillItem, SkillScope } from '@/types/protocol'

/**
 * Global / Workspace 多文件 Skills 技能包管理状态组合式函数。
 * 支持切换编辑主 SKILL.md 以及附属脚本/参考文件（scripts/*、references/*）。
 */
export function useSkills() {
  const skills = ref<SkillItem[]>([])
  const selectedSkill = ref<SkillDetail | null>(null)
  const activeFilePath = ref<string>('SKILL.md')
  const activeFileLanguage = ref<string>('markdown')
  const originalContent = ref('')
  const draftContent = ref('')
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const saveSuccessNotice = ref<string | null>(null)

  const workspaceSkills = computed(() => skills.value.filter((s) => s.scope === 'workspace'))
  const globalSkills = computed(() => skills.value.filter((s) => s.scope === 'global'))
  const isDirty = computed(
    () => selectedSkill.value !== null && draftContent.value !== originalContent.value,
  )

  function showNotice(text: string) {
    saveSuccessNotice.value = text
    setTimeout(() => {
      if (saveSuccessNotice.value === text) {
        saveSuccessNotice.value = null
      }
    }, 3200)
  }

  async function refreshSkills(resetSelection = false) {
    loading.value = true
    error.value = null
    try {
      skills.value = await apiClient.listSkills()
      if (resetSelection) {
        selectedSkill.value = null
      }
      const stillExists =
        selectedSkill.value &&
        skills.value.some(
          (s) => s.scope === selectedSkill.value!.scope && s.slug === selectedSkill.value!.slug,
        )
      if (!stillExists && skills.value.length > 0) {
        await selectSkill(skills.value[0].scope, skills.value[0].slug)
      } else if (skills.value.length === 0) {
        selectedSkill.value = null
        draftContent.value = ''
        originalContent.value = ''
      }
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      loading.value = false
    }
  }

  async function selectSkill(scope: SkillScope, slug: string) {
    error.value = null
    saveSuccessNotice.value = null
    try {
      const detail = await apiClient.getSkill(scope, slug)
      selectedSkill.value = detail
      activeFilePath.value = 'SKILL.md'
      activeFileLanguage.value = 'markdown'
      originalContent.value = detail.raw_content
      draftContent.value = detail.raw_content
    } catch (err) {
      error.value = (err as Error).message
    }
  }

  async function selectSkillFile(filePath: string) {
    if (!selectedSkill.value) return
    error.value = null
    saveSuccessNotice.value = null
    if (filePath === 'SKILL.md') {
      activeFilePath.value = 'SKILL.md'
      activeFileLanguage.value = 'markdown'
      originalContent.value = selectedSkill.value.raw_content
      draftContent.value = selectedSkill.value.raw_content
      return
    }
    try {
      const fileData = await apiClient.readSkillFile(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
        filePath,
      )
      activeFilePath.value = fileData.relative_path
      activeFileLanguage.value = fileData.language
      originalContent.value = fileData.content
      draftContent.value = fileData.content
    } catch (err) {
      error.value = (err as Error).message
    }
  }

  async function saveCurrentSkill() {
    if (!selectedSkill.value) return
    saving.value = true
    error.value = null
    saveSuccessNotice.value = null
    try {
      if (activeFilePath.value === 'SKILL.md') {
        const updated = await apiClient.updateSkill(
          selectedSkill.value.scope,
          selectedSkill.value.slug,
          draftContent.value,
        )
        selectedSkill.value = updated
        originalContent.value = updated.raw_content
        draftContent.value = updated.raw_content
        skills.value = await apiClient.listSkills()
        showNotice('SKILL.md 已保存并热同步，下一轮对话即刻生效')
      } else {
        const saved = await apiClient.saveSkillFile(
          selectedSkill.value.scope,
          selectedSkill.value.slug,
          activeFilePath.value,
          draftContent.value,
        )
        originalContent.value = saved.content
        draftContent.value = saved.content
        activeFileLanguage.value = saved.language
        selectedSkill.value = await apiClient.getSkill(
          selectedSkill.value.scope,
          selectedSkill.value.slug,
        )
        skills.value = await apiClient.listSkills()
        showNotice(`附属文件 ${saved.relative_path} 已保存`)
      }
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      saving.value = false
    }
  }

  async function createExtraFile(relativePath: string, initialContent: string) {
    if (!selectedSkill.value) return false
    saving.value = true
    error.value = null
    try {
      const saved = await apiClient.saveSkillFile(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
        relativePath,
        initialContent,
      )
      selectedSkill.value = await apiClient.getSkill(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
      )
      skills.value = await apiClient.listSkills()
      activeFilePath.value = saved.relative_path
      activeFileLanguage.value = saved.language
      originalContent.value = saved.content
      draftContent.value = saved.content
      showNotice(`已新增附属文件 ${saved.relative_path}`)
      return true
    } catch (err) {
      error.value = (err as Error).message
      return false
    } finally {
      saving.value = false
    }
  }

  async function deleteExtraFile(relativePath: string) {
    if (!selectedSkill.value || relativePath === 'SKILL.md') return
    saving.value = true
    error.value = null
    try {
      await apiClient.deleteSkillFile(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
        relativePath,
      )
      selectedSkill.value = await apiClient.getSkill(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
      )
      skills.value = await apiClient.listSkills()
      await selectSkillFile('SKILL.md')
      showNotice(`已删除附属文件 ${relativePath}`)
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      saving.value = false
    }
  }

  async function createSkill(
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ) {
    saving.value = true
    error.value = null
    try {
      const created = await apiClient.createSkill(scope, payload)
      skills.value = await apiClient.listSkills()
      selectedSkill.value = created
      activeFilePath.value = 'SKILL.md'
      activeFileLanguage.value = 'markdown'
      originalContent.value = created.raw_content
      draftContent.value = created.raw_content
      return true
    } catch (err) {
      error.value = (err as Error).message
      return false
    } finally {
      saving.value = false
    }
  }

  async function deleteCurrentSkill() {
    if (!selectedSkill.value) return
    const { scope, slug } = selectedSkill.value
    saving.value = true
    error.value = null
    try {
      await apiClient.deleteSkill(scope, slug)
      selectedSkill.value = null
      draftContent.value = ''
      originalContent.value = ''
      skills.value = await apiClient.listSkills()
      if (skills.value.length > 0) {
        await selectSkill(skills.value[0].scope, skills.value[0].slug)
      }
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      saving.value = false
    }
  }

  return {
    skills,
    workspaceSkills,
    globalSkills,
    selectedSkill,
    activeFilePath,
    activeFileLanguage,
    draftContent,
    isDirty,
    loading,
    saving,
    error,
    saveSuccessNotice,
    refreshSkills,
    selectSkill,
    selectSkillFile,
    saveCurrentSkill,
    createExtraFile,
    deleteExtraFile,
    createSkill,
    deleteCurrentSkill,
  }
}
