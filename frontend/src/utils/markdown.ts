import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'

/**
 * 统一的 Markdown 渲染引擎：内置 highlight.js 语法高亮、一键复制按钮与安全转义。
 */
const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
  highlight(str: string, lang: string): string {
    const safeLang = lang && hljs.getLanguage(lang) ? lang : ''
    const highlighted = safeLang
      ? hljs.highlight(str, { language: safeLang, ignoreIllegals: true }).value
      : md.utils.escapeHtml(str)

    const label = safeLang || 'code'
    return (
      `<div class="code-block-shell">` +
      `<div class="code-block-header">` +
      `<span>${label}</span>` +
      `<button type="button" class="copy-code-btn">复制代码</button>` +
      `</div>` +
      `<pre class="hljs"><code class="language-${label}">${highlighted}</code></pre>` +
      `</div>`
    )
  },
})

export function renderMarkdown(source: string): string {
  if (!source) return ''
  return md.render(source)
}

export function highlightCode(source: string, language: string): string {
  if (language && hljs.getLanguage(language)) {
    return hljs.highlight(source, { language, ignoreIllegals: true }).value
  }
  return md.utils.escapeHtml(source)
}
