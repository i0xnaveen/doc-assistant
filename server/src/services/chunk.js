const DEFAULT_MAX = 1000
const DEFAULT_OVERLAP = 150

// Split text into overlapping chunks, preferring paragraph then sentence boundaries.
// Written by hand (no framework) so every step is explainable:
//   1. break the text on blank lines (paragraphs)
//   2. break any oversized paragraph on sentence boundaries
//   3. greedily merge pieces up to `maxChars`
//   4. prepend a slice of the previous chunk as overlap to preserve context
export function splitText(text, { maxChars = DEFAULT_MAX, overlap = DEFAULT_OVERLAP } = {}) {
  const clean = text.replace(/\r\n/g, '\n').trim()
  if (!clean) return []

  const paragraphs = clean.split(/\n{2,}/)
  const pieces = []
  for (const paragraph of paragraphs) {
    if (paragraph.length <= maxChars) {
      pieces.push(paragraph)
      continue
    }
    // Oversized paragraph → split on sentence boundaries.
    let buffer = ''
    for (const sentence of paragraph.split(/(?<=[.!?])\s+/)) {
      if (buffer && (buffer + ' ' + sentence).length > maxChars) {
        pieces.push(buffer.trim())
        buffer = sentence
      } else {
        buffer = buffer ? `${buffer} ${sentence}` : sentence
      }
    }
    if (buffer.trim()) pieces.push(buffer.trim())
  }

  // Greedily merge adjacent pieces up to maxChars.
  const merged = []
  let current = ''
  for (const piece of pieces) {
    if (current && (current + '\n\n' + piece).length > maxChars) {
      merged.push(current.trim())
      current = piece
    } else {
      current = current ? `${current}\n\n${piece}` : piece
    }
  }
  if (current.trim()) merged.push(current.trim())

  if (overlap <= 0 || merged.length <= 1) return merged

  // Prepend a tail of the previous chunk so context isn't lost at boundaries.
  return merged.map((chunk, i) => {
    if (i === 0) return chunk
    const prev = merged[i - 1]
    const tail = prev.slice(Math.max(0, prev.length - overlap))
    return `${tail}\n\n${chunk}`.trim()
  })
}
