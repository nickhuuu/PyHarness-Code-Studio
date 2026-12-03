import { computed, ref } from 'vue'
import { apiClient } from '@/api/client'
import type {
  GitFileChangeItem,
  GitFileDiffResponse,
  WorkspaceFileContent,
  WorkspaceNode,
} from '@/types/protocol'

/**
 * 演示工作区文件树、只读预览、Git 变更总览与安全回滚状态管理。
 */
export function useWorkspace() {
  const tree = ref<WorkspaceNode[]>([])
  const previewFile = ref<WorkspaceFileContent | null>(null)
  const changes = ref<GitFileChangeItem[]>([])
  const activeDiff = ref<GitFileDiffResponse | null>(null)
  const loadingTree = ref(false)
  const loadingFile = ref(false)
  const loadingChanges = ref(false)
  const reverting = ref(false)
  const error = ref<string | null>(null)

  const agentModifiedCount = computed(() => changes.value.filter((c) => c.agent_modified).length)

  async function refreshTree() {
    loadingTree.value = true
    error.value = null
    try {
      tree.value = await apiClient.getWorkspaceTree()
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      loadingTree.value = false
    }
  }

  async function refreshChanges() {
    loadingChanges.value = true
    try {
      changes.value = await apiClient.listWorkspaceChanges()
    } catch {
      changes.value = []
    } finally {
      loadingChanges.value = false
    }
  }

  async function openFile(path: string) {
    loadingFile.value = true
    error.value = null
    try {
      previewFile.value = await apiClient.getWorkspaceFile(path)
    } catch (err) {
      error.value = (err as Error).message
    } finally {
      loadingFile.value = false
    }
  }

  function closePreview() {
    previewFile.value = null
  }

  async function openChangeDiff(path: string) {
    error.value = null
    try {
      activeDiff.value = await apiClient.getWorkspaceChangeDiff(path)
    } catch (err) {
      error.value = (err as Error).message
    }
  }

  function closeChangeDiff() {
    activeDiff.value = null
  }

  async function revertSingleFile(path: string): Promise<string[]> {
    reverting.value = true
    error.value = null
    try {
      const res = await apiClient.revertWorkspaceChanges({ scope: 'file', path })
      changes.value = res.remaining_changes
      if (activeDiff.value?.path === path) {
        activeDiff.value = null
      }
      await refreshTree()
      return res.reverted_files
    } catch (err) {
      error.value = (err as Error).message
      throw err
    } finally {
      reverting.value = false
    }
  }

  async function revertAgentChanges(): Promise<string[]> {
    reverting.value = true
    error.value = null
    try {
      const res = await apiClient.revertWorkspaceChanges({ scope: 'agent_only' })
      changes.value = res.remaining_changes
      activeDiff.value = null
      await refreshTree()
      return res.reverted_files
    } catch (err) {
      error.value = (err as Error).message
      throw err
    } finally {
      reverting.value = false
    }
  }

  return {
    tree,
    previewFile,
    changes,
    activeDiff,
    agentModifiedCount,
    loadingTree,
    loadingFile,
    loadingChanges,
    reverting,
    error,
    refreshTree,
    refreshChanges,
    openFile,
    closePreview,
    openChangeDiff,
    closeChangeDiff,
    revertSingleFile,
    revertAgentChanges,
  }
}
