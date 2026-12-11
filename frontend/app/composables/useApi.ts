type Opcoes = NonNullable<Parameters<typeof $fetch>[1]>

export function useApi() {
  const { apiBase } = useRuntimeConfig().public
  return $fetch.create({ baseURL: apiBase })
}

export function useAdminSession() {
  const token = useCookie<string | null>('admin_token', { maxAge: 12 * 60 * 60, sameSite: 'strict' })
  const api = useApi()

  async function login(senha: string) {
    const sessao = await api<{ token: string }>('/admin/login', { method: 'POST', body: { senha } })
    token.value = sessao.token
  }

  function adminFetch<T>(path: string, opcoes: Opcoes = {}) {
    return api<T>(path, { ...opcoes, headers: { Authorization: `Bearer ${token.value ?? ''}` } })
  }

  return { token, login, logout: () => (token.value = null), adminFetch }
}
