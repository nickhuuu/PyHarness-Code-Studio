import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import DiffViewerModal from '@/components/DiffViewerModal.vue'

describe('DiffViewerModal（Git 变更审查与安全回滚弹窗）', () => {
  it('Agent 修改的文件允许点击安全回滚并触发 revert 事件', async () => {
    const wrapper = mount(DiffViewerModal, {
      props: {
        diffData: {
          path: 'calculator.py',
          status: 'modified',
          diff: '--- a/calculator.py\n+++ b/calculator.py\n@@ -1,1 +1,1 @@\n-old\n+new',
          agent_modified: true,
          had_user_edits_before_agent: true,
          safe_to_revert: true,
        },
      },
    })

    expect(wrapper.text()).toContain('回滚将保留您原有的未提交修改')
    const revertBtn = wrapper.findAll('button').find((b) => b.text().includes('安全回滚此文件'))
    expect(revertBtn).toBeTruthy()
    expect(revertBtn!.attributes('disabled')).toBeUndefined()

    await revertBtn!.trigger('click')
    expect(wrapper.emitted('revert')?.[0]).toEqual(['calculator.py'])
  })

  it('仅含用户本地未提交修改的文件禁用回滚按钮以防止误覆盖', () => {
    const wrapper = mount(DiffViewerModal, {
      props: {
        diffData: {
          path: 'notes.txt',
          status: 'modified',
          diff: '--- a/notes.txt\n+++ b/notes.txt\n@@ -1,1 +1,1 @@\n-a\n+b',
          agent_modified: false,
          had_user_edits_before_agent: true,
          safe_to_revert: false,
        },
      },
    })

    expect(wrapper.text()).toContain('仅用户本地未提交修改（受保护）')
    const revertBtn = wrapper.findAll('button').find((b) => b.text().includes('安全回滚此文件'))
    expect(revertBtn!.attributes('disabled')).toBeDefined()
  })
})
