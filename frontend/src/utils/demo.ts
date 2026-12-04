/**
 * GitHub Pages 演示模式通用开关与子路径辅助函数。
 */

export const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === '1'
export const BASE_PATH = (import.meta.env.BASE_URL || '').replace(/\/$/, '')
export const GITHUB_REPO_URL = 'https://github.com/nickhuuu/PyHarness-Code-Studio'
export const DEMO_SESSION_KEY = 'pyharness_code_studio_demo_notice_seen_v1'

/**
 * 为根路径静态资源（<img src>、favicon、PDF/音频路径）或 window.location.assign 补齐子路径前缀。
 * 本地开发 BASE_PATH 为空时原样返回；已含 BASE_PATH 前缀时不会重复拼接。
 */
export function withBase(path: string): string {
  if (!BASE_PATH || !path.startsWith('/') || path.startsWith(`${BASE_PATH}/`)) {
    return path
  }
  return `${BASE_PATH}${path}`
}
