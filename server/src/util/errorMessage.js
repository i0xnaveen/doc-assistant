// Extract a concise human-readable message from an error.
// Gemini (@google/genai) throws ApiError whose `.message` is a raw JSON blob
// like {"error":{"code":400,"message":"API key not valid.",...}} — unwrap it.
export function cleanErrorMessage(err) {
  const raw = err?.message ?? String(err)
  try {
    const parsed = JSON.parse(raw)
    if (parsed?.error?.message) return parsed.error.message
  } catch {
    // not JSON — fall through and use the raw message
  }
  return raw
}
