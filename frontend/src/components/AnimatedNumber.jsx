import { useEffect, useRef, useState } from 'react'

const EASE_OUT_CUBIC = (t) => 1 - Math.pow(1 - t, 3)

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/**
 * A number that counts up to `value` instead of just appearing - the
 * dashboard's status counts change every time data loads or a filter is
 * applied, so this makes "what changed" readable at a glance instead of a
 * flat swap. Falls back to the plain value immediately for
 * prefers-reduced-motion or on first paint with value 0.
 */
function AnimatedNumber({ value, duration = 600, className = '' }) {
  const target = Number.isFinite(value) ? value : 0
  const [displayed, setDisplayed] = useState(target)
  const fromRef = useRef(target)
  const frameRef = useRef(null)

  useEffect(() => {
    if (prefersReducedMotion()) {
      setDisplayed(target)
      fromRef.current = target
      return
    }

    const from = fromRef.current
    if (from === target) return

    const start = performance.now()
    const animate = (now) => {
      const elapsed = now - start
      const progress = Math.min(1, elapsed / duration)
      const eased = EASE_OUT_CUBIC(progress)
      setDisplayed(Math.round(from + (target - from) * eased))
      if (progress < 1) {
        frameRef.current = requestAnimationFrame(animate)
      } else {
        fromRef.current = target
      }
    }
    frameRef.current = requestAnimationFrame(animate)

    return () => {
      if (frameRef.current) cancelAnimationFrame(frameRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, duration])

  return <span className={className}>{displayed}</span>
}

export default AnimatedNumber
