<script setup lang="ts">
import { mensagemDeErro, type EdicaoDetalhe } from '~/utils/tipos'

const props = defineProps<{ detalhe: EdicaoDetalhe }>()
const emit = defineEmits<{ mudou: [] }>()
const { adminFetch } = useAdminSession()
const toast = useToast()
const confirmando = ref<'encerrar' | 'anonimizar' | null>(null)

const textos = computed(() => ({
  encerrar: {
    titulo: `Encerrar a edição ${props.detalhe.ano}?`,
    descricao: 'Os links de votação param de funcionar. Categorias, votos e resultados continuam guardados.',
    botao: 'Encerrar edição',
    feito: 'Edição encerrada'
  },
  anonimizar: {
    titulo: 'Anonimizar os votos?',
    descricao: 'Cada voto deixa de ficar ligado ao link de quem votou. As contagens e os resultados não mudam. Não dá para desfazer.',
    botao: 'Anonimizar votos',
    feito: 'Votos anonimizados'
  }
}))

async function confirmar() {
  const acao = confirmando.value!
  confirmando.value = null
  try {
    await adminFetch(`/admin/edicoes/${props.detalhe.id}/${acao}`, { method: 'POST' })
    toast.add({ title: textos.value[acao].feito, color: 'success' })
    emit('mudou')
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
  }
}
</script>

<template>
  <div class="flex max-w-xl flex-col gap-8">
    <section>
      <h2 class="titulo text-2xl">
        Encerrar a edição
      </h2>
      <p class="mt-2 text-sm text-muted">
        Depois da cerimônia. Os links de votação param de funcionar e nada é apagado.
      </p>
      <p v-if="detalhe.encerrada" class="mt-4 inline-flex items-center gap-1 text-sm text-primary">
        <UIcon name="i-lucide-check" class="size-4" />
        Edição encerrada
      </p>
      <UButton v-else class="mt-4" color="neutral" variant="outline" @click="confirmando = 'encerrar'">
        Encerrar edição
      </UButton>
    </section>

    <section>
      <h2 class="titulo text-2xl">
        Anonimizar os votos
      </h2>
      <p class="mt-2 text-sm text-muted">
        Desliga cada voto do link de quem votou, como pede a LGPD. As contagens e os resultados ficam.
        Disponível depois de encerrar a edição.
      </p>
      <UButton class="mt-4" color="neutral" variant="outline" :disabled="!detalhe.encerrada" @click="confirmando = 'anonimizar'">
        Anonimizar votos
      </UButton>
    </section>

    <UModal
      :open="confirmando !== null"
      :title="confirmando ? textos[confirmando].titulo : ''"
      :description="confirmando ? textos[confirmando].descricao : ''"
      @update:open="(v: boolean) => !v && (confirmando = null)"
    >
      <template #footer>
        <UButton color="neutral" variant="ghost" @click="confirmando = null">
          Cancelar
        </UButton>
        <UButton @click="confirmar">
          {{ confirmando ? textos[confirmando].botao : '' }}
        </UButton>
      </template>
    </UModal>
  </div>
</template>
