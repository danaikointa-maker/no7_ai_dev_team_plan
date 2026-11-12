// Paging arithmetic shared by every table in the panel: no React, no DOM, so `node --test` pins it.
//
// Two rules matter and both are easy to get wrong in a component:
//   - a short page is the last page, so "next" has nowhere to go;
//   - a step never lands below zero, however the offset got there.

export type PageDirection = 'next' | 'prev'

export function pageStep(
  offset: number,
  returned: number,
  size: number,
  direction: PageDirection,
): number | null {
  const safeSize = Number.isFinite(size) ? Math.max(1, Math.trunc(size)) : 1
  const current = Number.isFinite(offset) ? Math.max(0, Math.trunc(offset)) : 0
  if (direction === 'prev') return current === 0 ? null : Math.max(0, current - safeSize)
  const safeReturned = Number.isFinite(returned) ? Math.max(0, Math.trunc(returned)) : 0
  return safeReturned < safeSize ? null : current + safeSize
}
