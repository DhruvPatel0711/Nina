import { useSyncExternalStore } from 'react'

// Light or dark, and the palette. Both sit on <html>; index.html sets them before the first paint, by the same rule.
export const PALETTES = [
  { id: 'fern', name: 'Fern', swatches: ['#1E6B4F', '#FFDD57'] },
  { id: 'harbour', name: 'Harbour', swatches: ['#1F5AA6', '#FFC27A'] },
  { id: 'mulberry', name: 'Mulberry', swatches: ['#8A2F5F', '#C5E86C'] },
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
