import mammoth from 'mammoth'
// Import the internal lib file directly to avoid pdf-parse's index.js "debug mode",
// which tries to read a bundled test PDF when there is no CommonJS parent module.
import pdf from 'pdf-parse/lib/pdf-parse.js'

export const SUPPORTED_EXTENSIONS = new Set(['.txt', '.md', '.markdown', '.pdf', '.docx'])

// Extract text from a file buffer as an array of { page, text } segments.
// Non-paginated formats (txt/md/docx) return a single segment with page = null;
// PDFs return one segment per page so citations can reference a page number.
export async function extractSegments(ext, buffer) {
  switch (ext) {
    case '.txt':
    case '.md':
    case '.markdown':
      return [{ page: null, text: buffer.toString('utf8') }]
    case '.docx': {
      const { value } = await mammoth.extractRawText({ buffer })
      return [{ page: null, text: value }]
    }
    case '.pdf':
      return extractPdfPages(buffer)
    default:
      return []
  }
}

async function extractPdfPages(buffer) {
  const pages = []
  await pdf(buffer, {
    // pagerender is invoked once per page, in order.
    pagerender: async (pageData) => {
      const content = await pageData.getTextContent()
      const text = content.items.map((item) => item.str).join(' ')
      pages.push(text)
      return text
    },
  })
  return pages
    .map((text, i) => ({ page: i + 1, text }))
    .filter((segment) => segment.text.trim().length > 0)
}
