import { useSyncExternalStore } from 'react'

// Light or dark, and the palette. Both sit on <html>; index.html sets them before the first paint, by the same rule.
export const PALETTES = [
  { id: 'titan', name: 'Titan', swatches: ['#F2D46F', '#7EB0F2'] },
  { id: 'lagoon', name: 'Lagoon', swatches: ['#68E0F2', '#F2D46F'] },
  { id: 'sierra', name: 'Sierra', swatches: ['#918AF2', '#A0F28A'] },
  { id: 'ember', name: 'Ember', swatches: ['#FF8A5B', '#FBCE03'] },
  { id: 'olive', name: 'Olive', swatches: ['#DBF27E', '#F285B4'] },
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
