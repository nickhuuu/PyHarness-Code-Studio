import { ref } from 'vue'
import { apiClient } from '@/api/client'
import type { WorkspaceFileContent, WorkspaceNode } from '@/types/protocol'

/**
 * 演示工作区文件树与只读预览状态管理。
 */
export function useWorkspace() {
  const tree = ref<WorkspaceNode[]>([])
  const previewFile = ref<WorkspaceFileContent | null>(null)
  const loadingTree = ref(false)
  const loadingFile = ref(false)
  const error = ref<string | null>(null)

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

  return {
    tree,
    previewFile,
    loadingTree,
    loadingFile,
    error,
    refreshTree,
    openFile,
    closePreview,
  }
}
