import { useEffect, useState } from 'react'

/**
 * True only while the browser's print dialog is actually open (fires for both a
 * window.print() call and the user's own Ctrl+P), false otherwise. Lets a page swap its
 * normal interactive view for a printable report only at the moment it's needed, instead of
 * always keeping a second, hidden copy of the same content in the DOM (SCRUM-64).
 */
export function usePrinting() {
  const [printing, setPrinting] = useState(false)

  useEffect(() => {
    const onBeforePrint = () => setPrinting(true)
    const onAfterPrint = () => setPrinting(false)
    window.addEventListener('beforeprint', onBeforePrint)
    window.addEventListener('afterprint', onAfterPrint)
    return () => {
      window.removeEventListener('beforeprint', onBeforePrint)
      window.removeEventListener('afterprint', onAfterPrint)
    }
  }, [])

  return printing
}
