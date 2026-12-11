<script setup lang="ts">
import type { Link } from '~/utils/tipos'

// Os tokens só existem nesta resposta: o banco guarda apenas o hash (R9).
const links = defineModel<Link[]>('links', { required: true })
const toast = useToast()
const url = (l: Link) => `${window.location.origin}/vote/${l.token}`

async function copiar(l: Link) {
  try {
    await navigator.clipboard.writeText(url(l))
    toast.add({ title: `Link de ${l.nome} copiado`, color: 'success' })
  } catch {
    toast.add({ title: 'Não deu para copiar. Selecione o link e copie à mão.', color: 'warning' })
  }
}
</script>

<template>
  <UModal
    :open="links.length > 0"
    title="Links de votação"
    description="Copie e mande cada link agora. Eles não aparecem de novo; se perder um, reemita."
    :dismissible="false"
    :close="false"
    @update:open="(o: boolean) => { if (!o) links = [] }"
  >
    <template #body>
      <ul class="divide-y divide-default">
        <li v-for="l in links" :key="l.votante_id" class="py-3">
          <div class="flex items-center justify-between gap-3">
            <span class="min-w-0 truncate">{{ l.nome }}</span>
            <UButton size="sm" variant="outline" icon="i-lucide-copy" @click="copiar(l)">
              Copiar link
            </UButton>
          </div>
          <UInput
            :model-value="url(l)"
            readonly
            size="sm"
            :aria-label="`Link de ${l.nome}`"
            class="mt-2 w-full"
            :ui="{ base: 'text-muted' }"
            @focus="(e: FocusEvent) => (e.target as HTMLInputElement).select()"
          />
        </li>
      </ul>
    </template>
    <template #footer>
      <UButton block color="neutral" variant="outline" @click="links = []">
        Já mandei os links
      </UButton>
    </template>
  </UModal>
</template>
