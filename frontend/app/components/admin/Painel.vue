<script setup lang="ts">
import { mensagemDeErro, type Edicao, type EdicaoDetalhe, type Pessoa } from '~/utils/tipos'

const { adminFetch } = useAdminSession()
const toast = useToast()

const edicoes = ref<Edicao[]>([])
const edicaoId = ref<number>()
const detalhe = ref<EdicaoDetalhe | null>(null)
const pessoas = ref<Pessoa[]>([])
const novoAno = ref(new Date().getFullYear())
const criando = ref(false)

async function carregarEdicao() {
  if (edicaoId.value === undefined) return
  ;[detalhe.value, pessoas.value] = await Promise.all([
    adminFetch<EdicaoDetalhe>(`/admin/edicoes/${edicaoId.value}`),
    adminFetch<Pessoa[]>('/admin/pessoas')
  ])
}

async function criarEdicao() {
  criando.value = true
  try {
    const e = await adminFetch<Edicao>('/admin/edicoes', { method: 'POST', body: { ano: novoAno.value } })
    edicoes.value = [e, ...edicoes.value].sort((a, b) => b.ano - a.ano)
    edicaoId.value = e.id
    toast.add({ title: `Edição ${e.ano} criada, já com o Ballon D'or`, color: 'success' })
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
  } finally {
    criando.value = false
  }
}

onMounted(async () => {
  edicoes.value = await adminFetch<Edicao[]>('/admin/edicoes')
  edicaoId.value = edicoes.value[0]?.id
})
watch(edicaoId, carregarEdicao)

const abas = [
  { label: 'Categorias', slot: 'categorias' as const, icon: 'i-lucide-trophy' },
  { label: 'Votantes', slot: 'votantes' as const, icon: 'i-lucide-link' },
  { label: 'Pessoas', slot: 'pessoas' as const, icon: 'i-lucide-users' },
  { label: 'Encerramento', slot: 'encerramento' as const, icon: 'i-lucide-archive' }
]
</script>

<template>
  <div>
    <div class="flex flex-wrap items-end justify-between gap-6 border-b border-default pb-8">
      <div v-if="edicoes.length" class="flex items-end gap-4">
        <p class="ano mt-3 text-8xl">
          {{ detalhe?.ano }}
        </p>
        <USelect
          v-if="edicoes.length > 1"
          v-model="edicaoId"
          :items="edicoes.map(e => ({ label: String(e.ano), value: e.id }))"
          aria-label="Trocar de edição"
          color="neutral"
          variant="ghost"
          class="mb-2 w-28"
        />
      </div>
      <form class="flex items-end gap-2" @submit.prevent="criarEdicao">
        <UFormField label="Nova edição" :ui="{ label: 'text-muted' }">
          <UInput v-model.number="novoAno" type="number" :min="2000" :max="2100" class="w-28" />
        </UFormField>
        <UButton type="submit" variant="outline" :loading="criando">
          Criar edição
        </UButton>
      </form>
    </div>

    <p v-if="!edicoes.length" class="py-16 text-muted">
      Nenhuma edição ainda. Crie a primeira acima para cadastrar categorias e votantes.
    </p>

    <UTabs
      v-else-if="detalhe"
      :items="abas"
      variant="link"
      class="mt-8"
      :ui="{ list: 'border-default', trigger: 'pb-3 shrink-0', label: 'overflow-visible', content: 'pt-8' }"
    >
      <template #categorias>
        <AdminCategorias :detalhe="detalhe" :pessoas="pessoas" @mudou="carregarEdicao" />
      </template>
      <template #votantes>
        <AdminVotantes :detalhe="detalhe" :pessoas="pessoas" @mudou="carregarEdicao" />
      </template>
      <template #pessoas>
        <AdminPessoas :pessoas="pessoas" @mudou="carregarEdicao" />
      </template>
      <template #encerramento>
        <AdminEncerramento :detalhe="detalhe" @mudou="carregarEdicao" />
      </template>
    </UTabs>
  </div>
</template>
