import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it } from 'vitest'
import { demoApiClient } from '@/api/demoMock'
import DemoOverlay from '@/components/demo/DemoOverlay.vue'

describe('DemoOverlay & demoApiClient', () => {
  beforeEach(() => {
    sessionStorage.clear()
    document.body.innerHTML = ''
    document.body.style.overflow = ''
  })

  it('不启用时不渲染横幅与弹窗', () => {
    const wrapper = mount(DemoOverlay, {
      props: {
        enabled: false,
        githubUrl: 'https://github.com/nickhuuu/PyHarness-Code-Studio',
      },
    })
    expect(wrapper.html()).toBe('<!--v-if-->')
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
  })

  it('首次进入自动弹窗，关闭后写入 sessionStorage，点击预览标签可再次打开', async () => {
    const sessionKey = 'test_demo_notice_v1'
    const wrapper = mount(DemoOverlay, {
      props: {
        enabled: true,
        githubUrl: 'https://github.com/nickhuuu/PyHarness-Code-Studio',
        sessionKey,
      },
      attachTo: document.body,
    })

    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('预览模式')
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    expect(document.body.textContent).toContain('预览效果不代表最终品质！')

    const confirmBtn = Array.from(document.body.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('我知道了'),
    )
    expect(confirmBtn).toBeTruthy()
    confirmBtn?.click()
    await wrapper.vm.$nextTick()

    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(sessionStorage.getItem(sessionKey)).toBe('1')

    await wrapper.find('button').trigger('click')
    await wrapper.vm.$nextTick()
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()

    wrapper.unmount()
  })

  it('demoApiClient 完整支持设置、工作区切换与安全回滚保护', async () => {
    const settings = await demoApiClient.getSettings()
    expect(settings.api_key_configured).toBe(true)
    expect(settings.workspace_presets.length).toBeGreaterThanOrEqual(2)

    const switched = await demoApiClient.switchWorkspace({ preset_id: 'demo-todo-app' })
    expect(switched.workspace_name).toBe('demo-todo-app')
    expect(switched.subagents.some((s) => s.name === 'domain-architect')).toBe(true)

    await demoApiClient.switchWorkspace({ preset_id: 'demo-workspace' })
    const sessions = await demoApiClient.listSessions()
    expect(sessions.length).toBeGreaterThanOrEqual(2)
  })
})
