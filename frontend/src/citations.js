// Turn citation markers like [1] into markdown links (#cite-1) so the renderer can make them
// clickable. Code spans and fenced code are left alone, and so are real links: [text](url).
export function linkCitations(markdown) {
  return markdown
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g) // odd positions are code; even positions are normal text
    .map((part, i) => (i % 2 === 1 ? part : part.replace(/\[(\d{1,3})\](?!\()/g, '[$1](#cite-$1)')))
    .join('')
}

// "#cite-3" -> 3, anything else -> null
export function citationNumber(href) {
  const m = href?.match(/^#cite-(\d+)$/)
  return m ? Number(m[1]) : null
}
