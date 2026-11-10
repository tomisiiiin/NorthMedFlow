import '@testing-library/jest-dom'

// jsdom doesn't implement ResizeObserver - stub it so components that use
// it (e.g. to size a canvas to its container) don't crash in tests. Fires
// once with a fixed, non-zero size as soon as observe() is called, so a
// component gated on "wait for a real size before rendering" still
// renders in tests - nothing here asserts on the exact dimensions.
if (typeof globalThis.ResizeObserver === 'undefined') {
  globalThis.ResizeObserver = class ResizeObserver {
    constructor(callback) {
      this.callback = callback
    }
    observe(element) {
      this.callback([{ target: element, contentRect: { width: 800, height: 600 } }])
    }
    unobserve() {}
    disconnect() {}
  }
}
