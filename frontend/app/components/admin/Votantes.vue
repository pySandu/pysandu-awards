<script setup lang="ts">
import { mensagemDeErro, type EdicaoDetalhe, type Link, type Pessoa, type Votante } from '~/utils/tipos'

const props = defineProps<{ detalhe: EdicaoDetalhe, pessoas: Pessoa[] }>()
const emit = defineEmits<{ mudou: [] }>()
const { adminFetch } = useAdminSession()
const toast = useToast()

const links = ref<Link[]>([])
const reemitindo = ref<Votante | null>(null)

const votantePor = computed(() => new Map(props.detalhe.votantes.map(v => [v.pessoa_id, v])))
const semLink = computed(() => props.detalhe.votantes.filter(v => !v.tem_link).length)

async function acao<T>(fn: () => Promise<T>) {
  try {
    const r = await fn()
    emit('mudou')
    return r
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
  }
}

function alternar(p: Pessoa, vota: boolean) {
  const v = votantePor.value.get(p.id)
  return acao(() => vota
    ? adminFetch(`/admin/edicoes/${props.detalhe.id}/votantes`, { method: 'POST', body: { pessoa_id: p.id } })
    : adminFetch(`/admin/votantes/${v!.id}`, { method: 'DELETE' }))
}

async function gerar() {
  links.value = await acao(() => adminFetch<Link[]>(`/admin/edicoes/${props.detalhe.id}/links`, { method: 'POST' })) ?? []
}

async function reemitir() {
  const v = reemitindo.value!
  reemitindo.value = null
  const link = await acao(() => adminFetch<Link>(`/admin/votantes/${v.id}/reemitir`, { method: 'POST' }))
  if (link) links.value = [link]
}
</script>

<template>
  <div class="max-w-2xl">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <p class="text-sm text-muted">
        Marque quem vota em {{ detalhe.ano }}. Cada um recebe um link pessoal para mandar no WhatsApp.
      </p>
      <UButton :disabled="!semLink" icon="i-lucide-link" @click="gerar">
        {{ semLink ? `Gerar ${semLink} ${semLink === 1 ? 'link' : 'links'}` : 'Todos têm link' }}
      </UButton>
    </div>

    <ul class="mt-6 divide-y divide-default">
      <li v-for="p in pessoas" :key="p.id" class="flex min-h-14 items-center justify-between gap-3 py-2">
        <USwitch
          :model-value="votantePor.has(p.id)"
          :label="p.nome"
          :disabled="votantePor.get(p.id)?.tem_link"
          @update:model-value="(vota: boolean) => alternar(p, vota)"
        />
        <div v-if="votantePor.get(p.id)?.tem_link" class="flex items-center gap-3">
          <span class="inline-flex items-center gap-1 text-sm text-muted">
            <UIcon name="i-lucide-check" class="size-4" />
            Link gerado
          </span>
          <UButton size="sm" color="neutral" variant="ghost" @click="reemitindo = votantePor.get(p.id)!">
            Reemitir link
          </UButton>
        </div>
      </li>
    </ul>
    <p v-if="!pessoas.length" class="py-10 text-muted">
      Cadastre as pessoas na aba Pessoas primeiro.
    </p>

    <UModal :open="!!reemitindo" title="Reemitir link" @update:open="(o: boolean) => { if (!o) reemitindo = null }">
      <template #body>
        <p>
          O link atual de {{ reemitindo?.nome }} para de funcionar na hora. Os votos já dados continuam valendo no link novo.
        </p>
      </template>
      <template #footer>
        <div class="flex w-full justify-end gap-2">
          <UButton color="neutral" variant="ghost" @click="reemitindo = null">
            Cancelar
          </UButton>
          <UButton @click="reemitir">
            Reemitir link
          </UButton>
        </div>
      </template>
    </UModal>

    <AdminLinks v-model:links="links" />
  </div>
</template>
