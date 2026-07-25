import { createHash } from 'node:crypto'
import { readdir, readFile } from 'node:fs/promises'
import { join, extname, basename } from 'node:path'
import { extractSegments, SUPPORTED_EXTENSIONS } from './extract.js'

const IGNORE_DIRS = new Set(['node_modules', '.git', '.svn', 'dist', 'build'])

// Recursively collect supported files under dirPath.
// Returns [{ path, filename, filetype, size, contentHash, segments }],
// where segments is [{ page, text }].
export async function loadDirectory(dirPath) {
  const results = []
  await walk(dirPath, results)
  return results
}

async function walk(dir, results) {
  const entries = await readdir(dir, { withFileTypes: true })
  for (const entry of entries) {
    const full = join(dir, entry.name)
    if (entry.isDirectory()) {
      if (IGNORE_DIRS.has(entry.name) || entry.name.startsWith('.')) continue
      await walk(full, results)
    } else if (entry.isFile()) {
      const ext = extname(entry.name).toLowerCase()
      if (!SUPPORTED_EXTENSIONS.has(ext)) continue
      const buffer = await readFile(full)
      const segments = await extractSegments(ext, buffer)
      results.push({
        path: full,
        filename: basename(full),
        filetype: ext.replace('.', ''),
        size: buffer.length,
        contentHash: createHash('sha256').update(buffer).digest('hex'),
        segments,
      })
    }
  }
}
