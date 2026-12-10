<script setup lang="ts">
// Mostra o conteúdo só depois que a API aceita a sessão de admin (R20).
const { token, login, logout, adminFetch } = useAdminSession()
const senha = ref('')
const erro = ref('')
const autenticado = ref(false)

async function verificar() {
  if (!token.value) return
  try {
    await adminFetch('/admin/sessao')
    autenticado.value = true
  } catch {
    logout()
  }
}

async function entrar() {
  erro.value = ''
  try {
    await login(senha.value)
    await verificar()
  } catch {
    erro.value = 'Acesso negado'
  } finally {
    senha.value = ''
  }
}

onMounted(verificar)
</script>

<template>
  <slot v-if="autenticado" />
  <form v-else class="mx-auto flex max-w-sm flex-col gap-3" @submit.prevent="entrar">
    <UFormField label="Senha de admin" :error="erro || undefined">
      <UInput v-model="senha" type="password" autocomplete="current-password" required class="w-full" />
    </UFormField>
    <UButton type="submit" block>Entrar</UButton>
  </form>
</template>
