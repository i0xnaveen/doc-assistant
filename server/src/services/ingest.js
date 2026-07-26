import { pool, toSqlVector } from '../db/pool.js'
import { loadDirectory } from '../loaders/loadDir.js'
import { splitText } from './chunk.js'
import { embed } from './embeddings.js'

// Ingest every supported file in a directory.
// onProgress is called after each file with { processed, total, file }.
export async function ingestDirectory(dirPath, onProgress = () => {}) {
  const files = await loadDirectory(dirPath)

  // Empty folder, or a folder whose files are all unsupported types.
  if (files.length === 0) {
    throw new Error(
      'No supported files found in this folder. Supported types: .txt, .md, .pdf, .docx',
    )
  }

  // Supported files exist but none held any readable text (empty files,
  // or e.g. scanned PDFs with no extractable text layer).
  const hasText = files.some((file) => file.segments.some((s) => s.text.trim().length > 0))
  if (!hasText) {
    throw new Error(
      `Found ${files.length} file(s), but none contain any readable text to index.`,
    )
  }

  const total = files.length
  let processed = 0
  let chunks = 0

  for (const file of files) {
    chunks += await ingestFile(file)
    processed += 1
    onProgress({ processed, total, file: file.path })
  }

  return { files: total, chunks }
}

// Index one file: skip if unchanged (hash match), else re-chunk + re-embed + replace.
// Each segment is chunked independently so page numbers survive into chunk metadata.
async function ingestFile(file) {
  const existing = await pool.query('SELECT content_hash FROM documents WHERE path = $1', [
    file.path,
  ])
  if (existing.rows[0]?.content_hash === file.contentHash) return 0 // incremental: unchanged

  // Build chunks across all segments, carrying each segment's page number.
  const chunkRows = []
  for (const segment of file.segments) {
    for (const piece of splitText(segment.text)) {
      chunkRows.push({ content: piece, page: segment.page })
    }
  }

  const vectors = chunkRows.length ? await embed(chunkRows.map((c) => c.content)) : []

  const client = await pool.connect()
  try {
    await client.query('BEGIN')

    const doc = await client.query(
      `INSERT INTO documents (path, filename, filetype, size_bytes, content_hash, status)
       VALUES ($1, $2, $3, $4, $5, 'indexed')
       ON CONFLICT (path) DO UPDATE SET
         filename = EXCLUDED.filename,
         filetype = EXCLUDED.filetype,
         size_bytes = EXCLUDED.size_bytes,
         content_hash = EXCLUDED.content_hash,
         status = 'indexed',
         indexed_at = now()
       RETURNING id`,
      [file.path, file.filename, file.filetype, file.size, file.contentHash],
    )
    const documentId = doc.rows[0].id

    // Replace any previous chunks for this document.
    await client.query('DELETE FROM chunks WHERE document_id = $1', [documentId])

    for (let i = 0; i < chunkRows.length; i += 1) {
      await client.query(
        `INSERT INTO chunks (document_id, chunk_index, content, embedding, metadata)
         VALUES ($1, $2, $3, $4::vector, $5)`,
        [
          documentId,
          i,
          chunkRows[i].content,
          toSqlVector(vectors[i]),
          JSON.stringify({ filename: file.filename, page: chunkRows[i].page }),
        ],
      )
    }

    await client.query('COMMIT')
    return chunkRows.length
  } catch (err) {
    await client.query('ROLLBACK')
    throw err
  } finally {
    client.release()
  }
}
