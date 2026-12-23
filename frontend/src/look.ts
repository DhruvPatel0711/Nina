import { useSyncExternalStore } from 'react'

// Light or dark, and the palette. Both sit on <html>; index.html sets them before the first paint, by the same rule.
export const PALETTES = [
  { id: 'titan', name: 'Titan', swatches: ['#F7CC43', '#8DBBF7'] },
  { id: 'lagoon', name: 'Lagoon', swatches: ['#43DBEA', '#FFD95E'] },
  { id: 'sierra', name: 'Sierra', swatches: ['#635AEA', '#9CEFB0'] },
  { id: 'ember', name: 'Ember', swatches: ['#FE894E', '#FFD43B'] },
  { id: 'olive', name: 'Olive', swatches: ['#C8E445', '#F9A3C6'] },
] as const

const listeners = new Set<() => void>()
const root = () => document.documentElement.dataset
const watch = (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn) } }

function set(key: 'theme' | 'palette', value: string) {
  root()[key] = value
  try { localStorage.setItem(`nina-${key}`, value) } catch { /* private window: it lasts until the page closes */ }
  listeners.forEach((fn) => fn())
}
export const setTheme = (v: 'light' | 'dark') => set('theme', v)
export const setPalette = (v: string) => set('palette', v)
export const useTheme = () => useSyncExternalStore(watch, () => root().theme as 'light' | 'dark')
export const usePalette = () => useSyncExternalStore(watch, () => root().palette!)
