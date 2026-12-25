// Document statuses, as the backend sends them:
//   PENDING     just uploaded, waiting for the worker
//   PROCESSING  the worker is extracting / chunking / embedding it
//   READY       searchable
//   FAILED      could not be processed (see the error message)
export const STATUS_LABEL = {
  PENDING: 'Queued',
  PROCESSING: 'Processing…',
  READY: 'Ready',
  FAILED: 'Failed',
}

// Still being worked on, so the list should keep refreshing. Anything that is not finished counts,
// so a status we don't know about can never silently stop the polling.
export const isInProgress = (status) => status !== 'READY' && status !== 'FAILED'
