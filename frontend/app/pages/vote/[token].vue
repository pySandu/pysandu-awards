<script setup lang="ts">
import { mensagemDeErro, type Cedula, type CategoriaCedula, type Voto } from '~/utils/tipos'

definePageMeta({ layout: 'mobile' })
useHead({ title: 'Sua cédula' })

const route = useRoute()
const api = useApi()
// O token vai no header: a API nunca o recebe na URL (R6).
const auth = { Authorization: `Bearer ${route.params.token}` }

const cedula = ref<Cedula | null>(null)
const erroCedula = ref('')
const salvando = ref<number | null>(null)
const erros = reactive<Record<number, string>>({})
const textos = reactive<Record<number, string>>({})
// Top 3 em montagem: só vai para a API quando todas as posições estão escolhidas.
const escolhas = reactive<Record<number, (number | undefined)[]>>({})
const PONTOS = ['3 pontos', '2 pontos', '1 ponto']
// Com menos de 3 opções (o próprio amigo não conta), ordena todas.
const posicoes = (c: CategoriaCedula) => Math.min(3, c.indicados.length)

const total = computed(() => cedula.value?.categorias.length ?? 0)
const votadas = computed(() => cedula.value?.categorias.filter(c => c.voto).length ?? 0)

async function carregar() {
  try {
    cedula.value = await api<Cedula>('/cedula', { headers: auth })
    // Não apaga o que o amigo está digitando.
    for (const c of cedula.value.categorias) {
      textos[c.id] ??= c.voto?.texto ?? ''
      escolhas[c.id] ??= [...(c.voto?.indicados ?? [])]
    }
  } catch (e) {
    // Numa nova busca, só um link recusado tira a cédula da tela; falha de rede, não.
    if (cedula.value && (e as { status?: number }).status !== 401) return
    erroCedula.value = mensagemDeErro(e, 'Não deu para abrir sua cédula. Confira o link e tente de novo.')
  }
}

// Ao voltar para a aba, busca de novo: o host pode ter aberto uma categoria na festa (R10).
const aoVoltar = () => document.visibilityState === 'visible' && carregar()
// Na cerimônia o desempate abre a qualquer momento: com a aba à vista, confere a cada 5 s (R3).
// shortcut: consulta a cada 5 s durante toda a votação, o que mantém o Neon acordado;
// ouvir /ao-vivo/eventos e buscar só na troca de passo se o custo pesar.
let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  carregar()
  document.addEventListener('visibilitychange', aoVoltar)
  timer = setInterval(() => document.visibilityState === 'visible' && salvando.value === null && carregar(), 5000)
})
onUnmounted(() => {
  document.removeEventListener('visibilitychange', aoVoltar)
  clearInterval(timer)
})

const erroDesempate = ref('')
async function votarDesempate(indicado_id: number) {
  erroDesempate.value = ''
  try {
    await api('/cedula/desempate', { method: 'PUT', body: { indicado_id }, headers: auth })
    cedula.value!.desempate!.voto = indicado_id
  } catch (e) {
    erroDesempate.value = mensagemDeErro(e, 'Seu voto não foi salvo. Tente de novo.')
    await carregar()
  }
}

// Cada escolha é salva na hora, antes de ir para a próxima categoria (R11).
async function votar(c: CategoriaCedula, corpo: Partial<Voto>) {
  salvando.value = c.id
  erros[c.id] = ''
  try {
    c.voto = await api<Voto>(`/cedula/votos/${c.id}`, { method: 'PUT', body: corpo, headers: auth })
    if (c.voto.texto !== null) textos[c.id] = c.voto.texto
    else escolhas[c.id] = [...c.voto.indicados]
  } catch (e) {
    erros[c.id] = mensagemDeErro(e, 'Seu voto não foi salvo. Tente de novo.')
  } finally {
    salvando.value = null
  }
}

// Escolher quem já está em outra posição troca os dois de lugar.
function escolher(c: CategoriaCedula, posicao: number, id: number) {
  const lista = [...(escolhas[c.id] ?? [])]
  const antes = lista.indexOf(id)
  if (antes !== -1) lista[antes] = lista[posicao]
  lista[posicao] = id
  escolhas[c.id] = lista
  // filter (não every): escolher o 2º antes do 1º deixa buracos no array.
  if (faltam(c) === 0) votar(c, { indicados: lista.slice(0, posicoes(c)) as number[] })
}

const faltam = (c: CategoriaCedula) =>
  posicoes(c) - (escolhas[c.id] ?? []).slice(0, posicoes(c)).filter(i => i !== undefined).length

function textoMudou(c: CategoriaCedula) {
  const t = textos[c.id]?.trim() ?? ''
  return t !== '' && t !== (c.voto?.texto ?? '')
}
</script>

<template>
  <div>
  <div v-if="erroCedula" class="py-28 text-center" role="alert">
    <p class="titulo text-4xl">
      Link sem efeito
    </p>
    <p class="mx-auto mt-4 max-w-xs text-muted">
      {{ erroCedula }}
    </p>
  </div>

  <p v-else-if="!cedula" class="py-28 text-center text-muted">
    Abrindo sua cédula…
  </p>

  <template v-else>
    <header class="border-b border-default pt-12 pb-8">
      <p class="text-sm text-muted">
        pySandu Awards
      </p>
      <p class="ano mt-1 text-8xl">
        {{ cedula.ano }}
      </p>
      <h1 class="titulo mt-6 text-3xl">
        A cédula de {{ cedula.nome }}
      </h1>
      <p class="mt-3 text-sm text-muted">
        Cada escolha fica salva na hora. Dá para parar e voltar depois pelo mesmo link.
      </p>
      <div v-if="total" class="mt-8">
        <p class="text-sm text-toned">
          {{ votadas }} de {{ total }} categorias votadas
        </p>
        <UProgress
          :model-value="votadas"
          :max="total"
          size="xs"
          class="mt-2"
          :aria-label="`${votadas} de ${total} categorias votadas`"
        />
      </div>
    </header>

    <section
      v-if="cedula.desempate"
      class="-mx-5 mt-8 border border-primary/50 bg-primary/5 px-5 py-8 sm:mx-0"
      aria-labelledby="desempate"
    >
      <p class="text-sm text-primary">
        Desempate ao vivo
      </p>
      <h2 id="desempate" class="titulo mt-1 text-[1.75rem]">
        {{ cedula.desempate.categoria }}
      </h2>
      <p class="mt-2 text-sm text-muted">
        Deu empate. Escolha entre os empatados antes de o co-host fechar a votação.
      </p>
      <URadioGroup
        v-if="cedula.desempate.indicados.length"
        :model-value="cedula.desempate.voto ?? undefined"
        :items="cedula.desempate.indicados.map(i => ({ label: i.nome, value: i.id }))"
        aria-labelledby="desempate"
        variant="card"
        size="xl"
        class="mt-5"
        :ui="{ fieldset: 'gap-2', item: 'min-h-12 items-center' }"
        @update:model-value="(id) => votarDesempate(Number(id))"
      />
      <p v-if="erroDesempate" role="alert" class="mt-3 text-sm text-error">
        {{ erroDesempate }}
      </p>
    </section>

    <p v-if="!total && !cedula.desempate" class="py-20 text-center text-muted">
      Nenhuma categoria está aberta agora. Volte quando o host abrir a votação.
    </p>

    <section
      v-for="c in cedula.categorias"
      :key="c.id"
      class="border-b border-default py-9"
      :aria-labelledby="`categoria-${c.id}`"
    >
      <div class="flex items-baseline justify-between gap-4">
        <h2 :id="`categoria-${c.id}`" class="titulo text-[1.75rem]">
          {{ c.nome }}
        </h2>
        <span v-if="c.voto" class="inline-flex shrink-0 items-center gap-1 text-sm text-primary">
          <UIcon name="i-lucide-check" class="size-4" />
          Votado
        </span>
      </div>

      <template v-if="!c.texto_livre">
        <div
          v-if="c.indicados.length"
          role="group"
          :aria-labelledby="`categoria-${c.id}`"
          class="mt-5 flex flex-col gap-3"
        >
          <UFormField
            v-for="(pontos, k) in PONTOS.slice(0, posicoes(c))"
            :key="k"
            :label="`${k + 1}º lugar`"
            :hint="pontos"
          >
            <USelectMenu
              :model-value="escolhas[c.id]?.[k]"
              :items="c.indicados.map(i => ({ label: i.nome, value: i.id }))"
              value-key="value"
              :disabled="salvando === c.id"
              :search-input="c.indicados.length > 6 ? { placeholder: 'Buscar' } : false"
              placeholder="Escolha"
              size="xl"
              class="w-full"
              @update:model-value="(id) => escolher(c, k, Number(id))"
            />
          </UFormField>
          <p v-if="faltam(c)" class="text-sm text-muted">
            {{ faltam(c) === 1 ? 'Falta 1 escolha' : `Faltam ${faltam(c)} escolhas` }} para salvar.
          </p>
        </div>
        <p v-else class="mt-4 text-sm text-muted">
          Você é o único indicado aqui, então não há em quem votar.
        </p>
      </template>

      <form v-else class="mt-5 flex flex-col gap-3" @submit.prevent="votar(c, { texto: textos[c.id] })">
        <UTextarea
          v-model="textos[c.id]"
          :maxlength="280"
          :rows="2"
          autoresize
          size="xl"
          placeholder="Escreva sua resposta"
          :aria-label="`Sua resposta para ${c.nome}`"
          class="w-full"
        />
        <div class="flex items-center justify-between gap-3">
          <span class="text-xs text-dimmed">{{ textos[c.id]?.length ?? 0 }}/280</span>
          <UButton
            type="submit"
            size="lg"
            :loading="salvando === c.id"
            :disabled="!textoMudou(c)"
          >
            {{ c.voto ? 'Trocar resposta' : 'Salvar resposta' }}
          </UButton>
        </div>
      </form>

      <p v-if="erros[c.id]" role="alert" class="mt-3 text-sm text-error">
        {{ erros[c.id] }}
      </p>
    </section>

    <p class="mt-10 text-xs text-dimmed">
      Seu voto fica ligado só a um código do seu link, nunca ao seu nome, e ninguém vê em quem você votou.
      Depois da cerimônia, nem esse código fica.
      <a
        href="https://github.com/pySandu/pysandu-awards/blob/main/docs/privacidade.md"
        target="_blank"
        rel="noopener noreferrer"
        class="underline underline-offset-2 hover:text-muted"
      >Como tratamos seus dados</a>
    </p>
  </template>
  </div>
</template>
