<script setup lang="ts">
import type { Link } from '~/utils/tipos'

// Os tokens só existem nesta resposta: o banco guarda apenas o hash (R9).
const links = defineModel<Link[]>('links', { required: true })
const toast = useToast()
const url = (l: Link) => `${window.location.origin}/vote/${l.token}`

async function copiar(l: Link) {
  await navigator.clipboard.writeText(url(l))
  toast.add({ title: `Link de ${l.nome} copiado`, color: 'success' })
}
</script>

<template>
  <UModal
    :open="links.length > 0"
    title="Links de votação"
    description="Copie e mande cada link agora. Eles não aparecem de novo; se perder um, reemita."
    :dismissible="false"
    @update:open="(o: boolean) => { if (!o) links = [] }"
  >
    <template #body>
      <ul class="divide-y divide-default">
        <li v-for="l in links" :key="l.votante_id" class="flex items-center justify-between gap-3 py-3">
          <span class="min-w-0 truncate">{{ l.nome }}</span>
          <UButton size="sm" variant="outline" icon="i-lucide-copy" @click="copiar(l)">
            Copiar link
          </UButton>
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
