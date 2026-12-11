<script setup lang="ts">
import { mensagemDeErro, type Pessoa } from '~/utils/tipos'

defineProps<{ pessoas: Pessoa[] }>()
const emit = defineEmits<{ mudou: [] }>()
const { adminFetch } = useAdminSession()
const toast = useToast()
const nome = ref('')

async function criar() {
  try {
    await adminFetch('/admin/pessoas', { method: 'POST', body: { nome: nome.value } })
    nome.value = ''
    emit('mudou')
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
  }
}
</script>

<template>
  <div class="max-w-xl">
    <p class="text-sm text-muted">
      Cada pessoa tem um só cadastro, usado em todas as edições como indicada e como votante.
    </p>
    <form class="mt-6 flex gap-2" @submit.prevent="criar">
      <UInput v-model="nome" placeholder="Nome" aria-label="Nome da pessoa" class="w-full" />
      <UButton type="submit" :disabled="!nome.trim()">
        Cadastrar pessoa
      </UButton>
    </form>
    <ul class="mt-6 divide-y divide-default">
      <li v-for="p in pessoas" :key="p.id" class="py-3">
        {{ p.nome }}
      </li>
    </ul>
  </div>
</template>
