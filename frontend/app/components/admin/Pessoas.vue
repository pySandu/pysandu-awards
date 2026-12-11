<script setup lang="ts">
import { mensagemDeErro, type Pessoa } from '~/utils/tipos'

defineProps<{ pessoas: Pessoa[] }>()
const emit = defineEmits<{ mudou: [] }>()
const { adminFetch } = useAdminSession()
const toast = useToast()
const nome = ref('')
const editando = ref<number | null>(null)
const novoNome = ref('')
const removendo = ref<Pessoa | null>(null)

async function salvar(path: string, opcoes: Parameters<typeof adminFetch>[1]) {
  try {
    await adminFetch(path, opcoes)
    emit('mudou')
    return true
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
    return false
  }
}

async function criar() {
  if (await salvar('/admin/pessoas', { method: 'POST', body: { nome: nome.value } })) nome.value = ''
}

function editar(p: Pessoa) {
  editando.value = p.id
  novoNome.value = p.nome
}

async function renomear(p: Pessoa) {
  if (novoNome.value.trim() === p.nome) return (editando.value = null)
  if (await salvar(`/admin/pessoas/${p.id}`, { method: 'PATCH', body: { nome: novoNome.value } })) editando.value = null
}

async function remover() {
  const p = removendo.value!
  removendo.value = null
  if (await salvar(`/admin/pessoas/${p.id}`, { method: 'DELETE' })) toast.add({ title: `${p.nome} removida(o).` })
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
      <li v-for="p in pessoas" :key="p.id" class="flex min-h-14 items-center gap-2 py-2">
        <form v-if="editando === p.id" class="flex w-full gap-2" @submit.prevent="renomear(p)">
          <UInput
            v-model="novoNome"
            autofocus
            :aria-label="`Novo nome de ${p.nome}`"
            class="w-full"
            @keydown.esc="editando = null"
          />
          <UButton type="submit" :disabled="!novoNome.trim()">
            Salvar
          </UButton>
          <UButton color="neutral" variant="ghost" @click="editando = null">
            Cancelar
          </UButton>
        </form>
        <template v-else>
          <span class="flex-1">{{ p.nome }}</span>
          <UButton
            icon="i-lucide-pencil"
            size="sm"
            color="neutral"
            variant="ghost"
            :aria-label="`Renomear ${p.nome}`"
            @click="editar(p)"
          />
          <UButton
            icon="i-lucide-trash-2"
            size="sm"
            color="error"
            variant="ghost"
            :aria-label="`Remover ${p.nome}`"
            @click="removendo = p"
          />
        </template>
      </li>
    </ul>

    <UModal
      :open="removendo !== null"
      :title="`Remover ${removendo?.nome}?`"
      description="O cadastro some de todas as edições. Quem já participa de uma edição não pode ser removido."
      @update:open="(v: boolean) => !v && (removendo = null)"
    >
      <template #footer>
        <UButton color="neutral" variant="ghost" @click="removendo = null">
          Cancelar
        </UButton>
        <UButton color="error" @click="remover">
          Remover
        </UButton>
      </template>
    </UModal>
  </div>
</template>
