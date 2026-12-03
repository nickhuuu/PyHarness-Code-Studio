import { computed, ref } from 'vue'
import { apiClient } from '@/api/client'
import type { SkillDetail, SkillItem, SkillScope } from '@/types/protocol'

/**
 * Global / Workspace Skills 管理状态组合式函数。
 */
export function useSkills() {
  const skills = ref<SkillItem[]>([])
  const selectedSkill = ref<SkillDetail | null>(null)
  const draftContent = ref('')
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const saveSuccessNotice = ref<string | null>(null)

  const workspaceSkills = computed(() => skills.value.filter((s) => s.scope === 'workspace'))
  const globalSkills = computed(() => skills.value.filter((s) => s.scope === 'global'))
  const isDirty = computed(
    () => selectedSkill.value !== null && draftContent.value !== selectedSkill.value.raw_content,
  )

  async function refreshSkills() {
    loading.value = true
    error.value = null
    try {
      skills.value = await apiClient.listSkills()
      if (!selectedSkill.value && skills.value.length > 0) {
        await selectSkill(skills.value[0].scope, skills.value[0].slug)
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
      draftContent.value = detail.raw_content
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
      const updated = await apiClient.updateSkill(
        selectedSkill.value.scope,
        selectedSkill.value.slug,
        draftContent.value,
      )
      selectedSkill.value = updated
      draftContent.value = updated.raw_content
      skills.value = await apiClient.listSkills()
      saveSuccessNotice.value = '已保存并即时同步至 Pydantic AI Skills，下一轮对话立即生效'
      setTimeout(() => {
        saveSuccessNotice.value = null
      }, 3200)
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
    draftContent,
    isDirty,
    loading,
    saving,
    error,
    saveSuccessNotice,
    refreshSkills,
    selectSkill,
    saveCurrentSkill,
    createSkill,
    deleteCurrentSkill,
  }
}
