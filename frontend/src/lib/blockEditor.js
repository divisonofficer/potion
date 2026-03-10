import { getTheme } from './fontCatalog'

let nextBlockId = 1

function makeBlockId() {
  const id = `block_${nextBlockId}`
  nextBlockId += 1
  return id
}

function blockTypeFromMarkdown(chunk) {
  if (chunk.startsWith('> [!')) return 'callout'
  if (/^%%toggle\s*/.test(chunk)) return 'toggle'
  if (/^%%image\s*/.test(chunk)) return 'image'
  if (/^%%audio\s*/.test(chunk)) return 'audio'
  if (/^%%ink\s*/.test(chunk)) return 'ink'
  if (/^%%ai-summary\s*/.test(chunk)) return 'ai_summary'
  if (/^\$\$[\s\S]*\$\$$/.test(chunk)) return 'math'
  if (/^#{1,3}\s/.test(chunk)) return 'heading'
  if (/^- /.test(chunk)) return 'bullet'
  if (/^%%memo\s*/.test(chunk)) return 'memo'
  return 'paragraph'
}

function blockTextFromMarkdown(type, chunk) {
  if (type === 'heading') return chunk.replace(/^#{1,3}\s/, '')
  if (type === 'bullet') return chunk.replace(/^- /gm, '')
  if (type === 'callout') return chunk.replace(/^> \[![A-Z]+\]\s*/i, '').replace(/^>\s?/gm, '')
  if (type === 'memo') return chunk.replace(/^%%memo\s*/i, '')
  if (type === 'toggle') return chunk.replace(/^%%toggle\s*/i, '')
  if (type === 'image') return chunk.replace(/^%%image\s*/i, '')
  if (type === 'audio') return chunk.replace(/^%%audio\s*/i, '')
  if (type === 'ink') return chunk.replace(/^%%ink\s*/i, '')
  if (type === 'ai_summary') return chunk.replace(/^%%ai-summary\s*/i, '')
  if (type === 'math') return chunk.replace(/^\$\$\s*/, '').replace(/\s*\$\$$/, '')
  return chunk
}

export function parseMarkdownToBlocks(markdown = '', noteMeta = null) {
  const theme = getTheme(noteMeta?.themeId)
  const chunks = markdown
    .split(/\n{2,}/)
    .map((part) => part.trim())
    .filter(Boolean)

  if (chunks.length === 0) {
    return [
      {
        id: makeBlockId(),
        type: 'heading',
        text: '',
        fontToken: theme.heading_font_token,
      },
      {
        id: makeBlockId(),
        type: 'paragraph',
        text: '',
        fontToken: theme.note_font_token,
      },
    ]
  }

  const styleMap = Object.fromEntries((noteMeta?.blockStyles ?? []).map((item) => [item.blockId, item]))
  return chunks.map((chunk, index) => {
    const blockId = noteMeta?.blockOrder?.[index] ?? makeBlockId()
    const styleRef = styleMap[blockId]
    const parsedType = blockTypeFromMarkdown(chunk)
    const type = styleRef?.blockType === 'raw_markdown' ? parsedType : styleRef?.blockType ?? parsedType
    const fallbackFontToken =
      type === 'heading'
        ? theme.heading_font_token
        : type === 'memo' || type === 'callout'
          ? theme.memo_font_token
          : theme.note_font_token

    return {
      id: blockId,
      type,
      text: blockTextFromMarkdown(type, chunk),
      fontToken: styleRef?.fontToken ?? fallbackFontToken,
    }
  })
}

export function serializeBlocksToMarkdown(blocks = []) {
  return blocks
    .map((block) => {
      const text = (block.text ?? '').trim()
      if (!text) return ''
      if (block.type === 'heading') return `## ${text}`
      if (block.type === 'bullet') {
        return text
          .split('\n')
          .map((line) => `- ${line.trim()}`)
          .join('\n')
      }
      if (block.type === 'callout') {
        return `> [!NOTE] ${text
          .split('\n')
          .join('\n> ')}`
      }
      if (block.type === 'memo') return `%%memo ${text}`
      if (block.type === 'toggle') return `%%toggle ${text}`
      if (block.type === 'image') return `%%image ${text}`
      if (block.type === 'audio') return `%%audio ${text}`
      if (block.type === 'ink') return `%%ink ${text}`
      if (block.type === 'ai_summary') return `%%ai-summary ${text}`
      if (block.type === 'math') return `$$ ${text} $$`
      return text
    })
    .filter(Boolean)
    .join('\n\n')
}

export function buildNoteMeta(blocks = [], currentMeta = {}) {
  return {
    version: 1,
    editorMode: 'block',
    themeId: currentMeta?.themeId ?? 'default-study',
    noteFontToken: currentMeta?.noteFontToken ?? getTheme(currentMeta?.themeId).note_font_token,
    blockOrder: blocks.map((block) => block.id),
    blockStyles: blocks
      .filter((block) => block.fontToken)
      .map((block) => ({
        blockId: block.id,
        blockType: block.type,
        fontToken: block.fontToken,
      })),
  }
}

export function createBlock(type = 'paragraph', noteMeta = {}) {
  const theme = getTheme(noteMeta?.themeId)
  const fontToken =
    type === 'heading'
      ? theme.heading_font_token
      : type === 'memo' || type === 'callout'
        ? theme.memo_font_token
        : theme.note_font_token

  return {
    id: makeBlockId(),
    type,
    text: '',
    fontToken,
  }
}

export function getDefaultFontTokenForBlock(type = 'paragraph', noteMeta = {}) {
  return createBlock(type, noteMeta).fontToken
}
