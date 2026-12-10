import { useEffect, useRef, useState } from 'react'

export interface AsyncState<T> {
  data: T | null
  error: Error | null
  loading: boolean
  reload: () => void
}

/** Load data on mount and whenever `deps` change; `loading` is derived, not stored. */
export function useAsync<T>(load: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [nonce, setNonce] = useState(0)
  const requestKey = `${JSON.stringify(deps)}#${nonce}`
  const [state, setState] = useState<{ key: string | null; data: T | null; error: Error | null }>({
    key: null,
    data: null,
    error: null,
  })
  const loadRef = useRef(load)
  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    let active = true
    loadRef.current().then(
      (data) => active && setState({ key: requestKey, data, error: null }),
      (error: Error) => active && setState((s) => ({ key: requestKey, data: s.data, error })),
    )
    return () => {
      active = false
    }
  }, [requestKey])

  return {
    data: state.data,
    error: state.error,
    loading: state.key !== requestKey,
    reload: () => setNonce((n) => n + 1),
  }
}
