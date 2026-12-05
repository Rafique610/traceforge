import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react'

export type ToastTone = 'ok' | 'bad' | 'info' | 'warn'
interface Toast {
  id: number
  tone: ToastTone
  text: string
}

const Ctx = createContext<(text: string, tone?: ToastTone) => void>(() => {})

/** Toast notifier; a no-op outside the provider (components rendered alone in tests). */
export const useToast = () => useContext(Ctx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([])
  const next = useRef(0)
  const push = useCallback((text: string, tone: ToastTone = 'ok') => {
    const id = ++next.current
    setItems((xs) => [...xs.slice(-3), { id, tone, text }])
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 4200)
  }, [])
  return (
    <Ctx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast toast-${t.tone}`}>
            {t.text}
            <button type="button" className="toast-x" aria-label="Dismiss" onClick={() => setItems((xs) => xs.filter((x) => x.id !== t.id))}>
              ×
            </button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  )
}
