import { useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from './client'

/**
 * Load data from the API: const { data, loading, error, reload } = useFetch<Course[]>('/courses/')
 * Pass null as the url to skip loading.
 */
export function useFetch<T>(url: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(url !== null)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    if (url === null) return
    setLoading(true)
    setError('')
    try {
      const response = await api.get<T>(url)
      setData(response.data)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoading(false)
    }
  }, [url])

  useEffect(() => {
    load()
  }, [load])

  return { data, loading, error, reload: load, setData }
}
