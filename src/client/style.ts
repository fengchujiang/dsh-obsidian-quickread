/** 把 esbuild text-loader 内联的 CSS 注入一次 <style>（幂等更新，支持 HMR 热更）。 */

const STYLE_ATTR = 'data-pkw-style'

/**
 * 注入样式。
 *
 * 坑：早期实现用模块级 `let injected = false` 做「只注入一次」保护，
 * 但 DSH 客户端模块可能被 HMR 局部重载——此时模块变量重置/或旧模块仍在，
 * 会出现「JS 逻辑更新了、CSS 却还是旧版」的假象（改样式不生效）。
 *
 * 现在改为**幂等更新**：已存在同属性的 <style> 就替换 textContent，
 * 保证每次模块加载后页面样式一定是当前 bundle 的版本。
 */
export function injectStyle(css: string): void {
  if (typeof document === 'undefined' || !css) return
  const head = document.head
  if (!head) return

  // 查找已注入的样式标签（测试桩 DOM 可能没有 querySelector，逐层降级）
  let existing: HTMLStyleElement | null = null
  if (typeof document.querySelector === 'function') {
    existing = document.querySelector(`style[${STYLE_ATTR}]`) as HTMLStyleElement | null
  } else if (typeof document.getElementsByTagName === 'function') {
    const tags = document.getElementsByTagName('style')
    for (let i = 0; i < (tags?.length || 0); i += 1) {
      const t = tags[i] as HTMLStyleElement
      if (t && t.getAttribute && t.getAttribute(STYLE_ATTR)) {
        existing = t
        break
      }
    }
  }

  if (existing) {
    if (existing.textContent !== css) existing.textContent = css
    return
  }

  const tag = document.createElement('style')
  if (tag && typeof tag.setAttribute === 'function') tag.setAttribute(STYLE_ATTR, '1')
  tag.textContent = css
  head.appendChild(tag)
}
