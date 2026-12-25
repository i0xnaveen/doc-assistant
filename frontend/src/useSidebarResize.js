import { useEffect, useState } from 'react'

// The sidebar, ChatGPT style:
//  * It has a default width and its contents keep a fixed size (nothing is scaled).
//  * The Documents component has a fixed minimum size, and MIN_WIDTH is exactly the sidebar width
//    that fits it. Drag the divider narrower than that and the sidebar closes completely instead of
//    squeezing the component. A button in the chat header opens it again.
//  * Drag wider (up to MAX_WIDTH) to show more of long chat and document titles.
//  * Width and open/closed are remembered between visits.
const WIDTH_KEY = 'sidebarWidth'
const OPEN_KEY = 'sidebarOpen'
export const DEFAULT_WIDTH = 280 // px
export const MIN_WIDTH = 240 // px: the Documents component's fixed width (14rem) + the sidebar's side padding
export const MAX_WIDTH = 560

// What dragging the divider to cursor position x (px from the left edge) does.
export function resolveDrag(x, maxWidth) {
  if (x < MIN_WIDTH) return { close: true } // narrower than the Documents component: close
  return { close: false, width: Math.min(maxWidth, Math.round(x)) }
}

export function useSidebarResize() {
  const [saved, setSaved] = useState(() => {
    const v = Number(localStorage.getItem(WIDTH_KEY))
    return v > 0 ? v : DEFAULT_WIDTH
  })
  const [open, setOpenState] = useState(() => localStorage.getItem(OPEN_KEY) !== '0')
  const [vw, setVw] = useState(() => window.innerWidth)
  const [resizing, setResizing] = useState(false)

  // Track the window size so the sidebar can be capped at half of it.
  useEffect(() => {
    const onResize = () => setVw(window.innerWidth)
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  const maxWidth = Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, Math.floor(vw * 0.5))) // at most half the window
  const clamp = (w) => Math.min(maxWidth, Math.max(MIN_WIDTH, Math.round(w)))
  const width = clamp(saved)

  const setOpen = (value) => {
    setOpenState(value)
    localStorage.setItem(OPEN_KEY, value ? '1' : '0')
  }
  const commit = (w) => {
    const next = clamp(w)
    setSaved(next)
    localStorage.setItem(WIDTH_KEY, String(next))
  }

  // Props to spread on the divider element.
  const handleProps = {
    role: 'separator',
    'aria-orientation': 'vertical',
    'aria-label': 'Resize sidebar',
    'aria-valuenow': width,
    'aria-valuemin': MIN_WIDTH,
    'aria-valuemax': maxWidth,
    tabIndex: 0,
    title: 'Drag to resize · double-click to reset',
    onPointerDown: (e) => {
      e.currentTarget.setPointerCapture(e.pointerId) // keep receiving moves even if the cursor leaves the divider
      e.preventDefault() // no text selection while dragging
      setResizing(true)
    },
    onPointerMove: (e) => {
      if (!resizing) return
      const drag = resolveDrag(e.clientX, maxWidth) // the sidebar starts at x = 0, so its width is the cursor position
      if (drag.close) {
        // The saved width is kept for when it is reopened.
        setResizing(false)
        setOpen(false)
      } else {
        setSaved(drag.width)
      }
    },
    onPointerUp: (e) => {
      if (!resizing) return
      setResizing(false)
      commit(e.clientX) // (a drag that closed the sidebar already ended, so this only runs for real resizes)
    },
    onPointerCancel: () => setResizing(false),
    onDoubleClick: () => commit(DEFAULT_WIDTH),
    onKeyDown: (e) => {
      const step = e.shiftKey ? 48 : 16
      if (e.key === 'ArrowLeft') {
        if (width - step < MIN_WIDTH) setOpen(false) // would be narrower than the Documents component
        else commit(width - step)
      } else if (e.key === 'ArrowRight') commit(width + step)
      else if (e.key === 'Home') commit(DEFAULT_WIDTH)
      else return
      e.preventDefault()
    },
  }

  return { width, open, setOpen, toggle: () => setOpen(!open), resizing, handleProps }
}
