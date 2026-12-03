import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ApprovalCard from '@/components/ApprovalCard.vue'

describe('ApprovalCard（工具审批交互组件）', () => {
  it('展示 Unified Diff 并在点击拒绝时透传用户填写的反馈原因', async () => {
    const wrapper = mount(ApprovalCard, {
      props: {
        approvals: [
          {
            tool_call_id: 'call_edit_99',
            tool_name: 'edit_file',
            args: { path: 'calculator.py' },
            reason: '需用户确认文件修改',
            category: 'file_edit',
            diff_preview: '--- a/calculator.py\n+++ b/calculator.py\n@@ -1,1 +1,1 @@\n-old\n+new',
            target_path: 'calculator.py',
            command: null,
            agent_path: ['self'],
          },
        ],
      },
    })

    expect(wrapper.text()).toContain('calculator.py')
    expect(wrapper.text()).toContain('+new')
    expect(wrapper.text()).toContain('来自 Subagent @self')

    await wrapper.find('input[type="text"]').setValue('请先补充注释再修改')
    const denyButton = wrapper.findAll('button').find((b) => b.text().includes('拒绝'))
    expect(denyButton).toBeTruthy()
    await denyButton!.trigger('click')

    const emitted = wrapper.emitted('submit')
    expect(emitted).toBeTruthy()
    expect(emitted![0][0]).toEqual([
      {
        tool_call_id: 'call_edit_99',
        approved: false,
        message: '请先补充注释再修改',
      },
    ])
  })
})
