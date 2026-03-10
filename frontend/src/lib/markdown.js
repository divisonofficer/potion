import { marked } from 'marked'
import DOMPurify from 'dompurify'
import markedKatex from 'marked-katex-extension'

function sanitizeHtml(html = '') {
  return typeof DOMPurify?.sanitize === 'function' ? DOMPurify.sanitize(html) : html
}

marked.setOptions({
  gfm: true,
  breaks: true,
})

const renderer = new marked.Renderer()

renderer.code = ({ text, lang }) => {
  const safeLang = lang ? sanitizeHtml(lang) : ''
  const safeText = sanitizeHtml(text)
  return `
    <pre class="md-code-block">
      ${safeLang ? `<div class="md-code-language">${safeLang}</div>` : ''}
      <code>${safeText}</code>
    </pre>
  `
}

marked.use(markedKatex({
  throwOnError: false,
  nonStandard: true,
}))

export function renderMarkdownPreview(markdown = '') {
  const trimmed = markdown.trim()
  if (!trimmed) return ''
  const rawHtml = marked.parse(trimmed, { async: false, renderer })
  return sanitizeHtml(rawHtml)
}
