<script setup lang="ts">
import type { Tela } from '~/utils/tipos'

definePageMeta({ layout: 'fullscreen' })
useHead({ title: 'Ao vivo' })

const { apiBase } = useRuntimeConfig().public
const tela = ref<Tela | null>(null)
const conectado = ref(false)
let fonte: EventSource | undefined
let religar: ReturnType<typeof setTimeout> | undefined

// O primeiro evento de cada conexão é o passo atual: ao voltar a rede, o telão se acerta sozinho (R1).
function conectar() {
  fonte = new EventSource(`${apiBase}/ao-vivo/eventos`)
  fonte.onopen = () => (conectado.value = true)
  fonte.onmessage = (e) => (tela.value = JSON.parse(e.data))
  fonte.onerror = () => {
    conectado.value = false
    // Erro HTTP (ex.: API acordando no Render) fecha a fonte de vez; a queda de rede, não.
    if (fonte?.readyState === EventSource.CLOSED) religar = setTimeout(conectar, 3000)
  }
}

onMounted(conectar)
onUnmounted(() => {
  clearTimeout(religar)
  fonte?.close()
})
</script>

<template>
  <div class="@container flex min-h-dvh w-full items-center justify-center">
    <TelaoPasso v-if="tela" :tela="tela" />
    <p v-else class="text-[2cqw] text-muted">
      Conectando ao vivo…
    </p>
    <span
      v-if="!conectado && tela"
      class="fixed right-4 bottom-4 size-3 rounded-full bg-error"
      role="status"
      aria-label="Sem conexão; tentando de novo"
    />
  </div>
</template>
