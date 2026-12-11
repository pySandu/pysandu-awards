<script setup lang="ts">
import { mensagemDeErro, type Controle, type Edicao } from '~/utils/tipos'

const { adminFetch } = useAdminSession()
const toast = useToast()
const edicao = ref<Edicao | null>(null)
const c = ref<Controle | null>(null)
const enviando = ref(false)
const escolhidas = ref<string[]>([])
const semEdicao = ref(false)

const url = computed(() => `/admin/edicoes/${edicao.value!.id}/revelacao`)
const livre = computed(() => !c.value?.passo || c.value.passo === 'vencedor')
const encerrada = computed(() => c.value?.tela.ballon_dor && c.value.passo === 'vencedor')
const textoLivre = computed(() => c.value?.passo === 'categoria' && c.value.respostas.length > 0)

const proximo = computed(() => {
  const v = c.value
  if (!v) return ''
  if (encerrada.value) return 'Cerimônia encerrada'
  switch (v.passo) {
    case 'categoria': return textoLivre.value ? 'Revelar as respostas escolhidas' : 'Mostrar os indicados'
    case 'indicados': return 'Revelar o vencedor'
    case 'empate': return 'Fechar o desempate e revelar'
    default:
      if (v.repetir) return `Mostrar “${v.repetir}” de novo`
      if (v.pendentes[0]) return `Mostrar “${v.pendentes[0].nome}”`
      return v.ballon_liberado ? 'Mostrar o Ballon D\'or' : 'Nada para revelar'
  }
})
const podeAvancar = computed(() => {
  const v = c.value
  if (!v || encerrada.value) return false
  if (textoLivre.value) return escolhidas.value.length > 0
  return !livre.value || !!v.repetir || v.pendentes.length > 0 || v.ballon_liberado
})

async function carregar() {
  if (!edicao.value) {
    const edicoes = await adminFetch<Edicao[]>('/admin/edicoes')
    edicao.value = edicoes.reduce<Edicao | null>((a, e) => (!a || e.ano > a.ano ? e : a), null)
    semEdicao.value = !edicao.value
    if (!edicao.value) return
  }
  c.value = await adminFetch<Controle>(url.value)
}

async function comando(caminho: string, body: object) {
  enviando.value = true
  try {
    c.value = await adminFetch<Controle>(`${url.value}/${caminho}`, { method: 'POST', body })
    escolhidas.value = []
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
    await carregar()
  } finally {
    enviando.value = false
  }
}

const avancar = () =>
  comando('avancar', { revelando_id: c.value!.revelando_id, passo: c.value!.passo, textos: escolhidas.value })
const voltar = () => comando('voltar', { revelando_id: c.value!.revelando_id, passo: c.value!.passo })
const iniciar = (categoria_id: number) => comando('iniciar', { categoria_id })

// Votos do desempate e categorias abertas mudam durante a festa.
let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  carregar()
  timer = setInterval(() => !enviando.value && !semEdicao.value && carregar().catch(() => {}), 2000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <p v-if="!c" class="text-muted">
    {{ semEdicao ? 'Crie uma edição no Admin primeiro.' : 'Carregando…' }}
  </p>

  <div v-else class="grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
    <div class="flex flex-col gap-6">
      <div>
        <p class="text-sm text-toned">
          {{ c.reveladas }} de {{ c.total }} categorias reveladas
        </p>
        <UProgress :model-value="c.reveladas" :max="Math.max(c.total, 1)" size="xs" class="mt-2" />
      </div>

      <section aria-label="O que o telão mostra agora">
        <div class="@container flex aspect-video items-center overflow-hidden border border-default bg-black">
          <TelaoPasso :tela="c.tela" />
        </div>
        <p class="mt-2 text-xs text-dimmed">
          O telão (/live) mostra exatamente isto
        </p>
      </section>

      <fieldset v-if="textoLivre" class="flex flex-col gap-2">
        <legend class="mb-2 text-sm text-toned">
          Escolha a resposta vencedora (ou mais de uma, para dividir o prêmio)
        </legend>
        <UCheckbox
          v-for="r in c.respostas"
          :key="r"
          :model-value="escolhidas.includes(r)"
          :label="r"
          variant="card"
          @update:model-value="(v) => escolhidas = v ? [...escolhidas, r] : escolhidas.filter(x => x !== r)"
        />
      </fieldset>

      <p v-if="c.passo === 'empate'" class="text-toned">
        Desempate aberto: {{ c.votos_desempate }} {{ c.votos_desempate === 1 ? 'voto recebido' : 'votos recebidos' }}
      </p>

      <!-- Voltar só muda o telão: resultado já revelado não é apurado de novo. -->
      <div class="flex gap-2">
        <UButton
          size="xl"
          color="neutral"
          variant="outline"
          icon="i-lucide-arrow-left"
          :disabled="!c.passo || enviando"
          aria-label="Voltar um passo no telão"
          @click="voltar"
        />
        <UButton size="xl" block :loading="enviando" :disabled="!podeAvancar" @click="avancar">
          {{ proximo }}
        </UButton>
      </div>
    </div>

    <aside class="flex flex-col gap-4">
      <h2 class="titulo text-2xl">
        A revelar
      </h2>
      <ul class="divide-y divide-default border-y border-default">
        <li v-for="p in c.pendentes" :key="p.id" class="flex min-h-12 items-center gap-2 py-2">
          <span class="flex-1">
            {{ p.nome }}
            <span v-if="p.aberta" class="block text-xs text-dimmed">Votação aberta; fecha ao revelar</span>
          </span>
          <UButton
            v-if="p.id !== c.revelando_id"
            size="sm"
            color="neutral"
            variant="outline"
            :disabled="!livre || enviando"
            @click="iniciar(p.id)"
          >
            Revelar
          </UButton>
          <span v-else class="text-xs text-primary">No telão</span>
        </li>
        <li class="flex min-h-12 items-center gap-2 py-2">
          <span class="flex-1">
            Ballon D'or
            <span class="block text-xs text-dimmed">
              {{ encerrada ? 'Revelado' : c.pendentes.length ? `Libera depois de ${c.pendentes.length} ${c.pendentes.length === 1 ? 'categoria' : 'categorias'}` : 'Liberado' }}
            </span>
          </span>
          <UButton
            v-if="!encerrada && c.revelando_id !== c.ballon_id"
            size="sm"
            :disabled="!c.ballon_liberado || !livre || enviando"
            @click="iniciar(c.ballon_id)"
          >
            Revelar
          </UButton>
        </li>
      </ul>
    </aside>
  </div>
</template>
