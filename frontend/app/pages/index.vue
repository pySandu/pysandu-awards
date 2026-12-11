<script setup lang="ts">
import type { ResultadoOut, Tela } from '~/utils/tipos'

useHead({ title: 'pySandu Awards' })
useSeoMeta({ description: 'A premiação anual da turma: votação secreta, top 3 de cada um e revelação ao vivo no telão.' })

const api = useApi()
// No cliente: a API pode estar acordando no Render, e a página não espera por ela.
const { data: tela } = useLazyAsyncData('inicio-tela', () => api<Tela>('/ao-vivo'), { server: false })
const { data: reveladas } = useLazyAsyncData('inicio-resultados', () => api<ResultadoOut[]>('/resultados'), { server: false })

// shortcut: sem edição aberta (ou API fora), mostra o ano corrente.
const ano = computed(() => tela.value?.ano ?? new Date().getFullYear())
const aoVivo = computed(() => !!tela.value?.passo)
// Fora da cerimônia, o telão de exemplo abre uma categoria qualquer, sem resultado nenhum.
const telao = computed<Tela>(() => aoVivo.value
  ? tela.value!
  : { ano: ano.value, passo: 'categoria', categoria: 'Melhor músico', ballon_dor: false, indicados: [], empatados: [], vencedores: [], podio: [] })
const nomes = (r: ResultadoOut) => {
  const l = r.vencedores.map(v => v.nome)
  return l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l.at(-1)}` : l[0]
}

const ATOS = [
  {
    n: 'I',
    titulo: 'As indicações',
    texto: 'O host monta as categorias: indicados escolhidos a dedo, o grupo inteiro concorrendo ou uma pergunta para responder por escrito.'
  },
  {
    n: 'II',
    titulo: 'A cédula',
    texto: 'Cada amigo recebe um link só seu e monta o próprio pódio. O 1º lugar vale 3 pontos, o 2º vale 2 e o 3º vale 1. Ninguém vota em si mesmo.'
  },
  {
    n: 'III',
    titulo: 'Os envelopes',
    texto: 'Ninguém vê parcial. Na festa, o co-host abre categoria por categoria no telão. Empate em pontos vai para quem teve mais votos em 1º; se ainda empatar, a sala vota na hora.'
  },
  {
    n: 'IV',
    titulo: 'O Ballon D’or',
    texto: 'Ninguém vota nele. Fecha a noite e vai para quem venceu mais categorias.'
  }
]
</script>

<template>
  <div>
    <!-- Abertura: o ano, a promessa e o próprio telão subindo da borda. -->
    <section class="flex min-h-dvh flex-col items-center pt-20 text-center sm:pt-24">
      <p class="text-sm text-muted">
        pySandu Awards
      </p>
      <p class="ano mt-3 text-[clamp(6rem,28vw,14rem)]">
        {{ ano }}
      </p>
      <span class="mt-8 h-px w-16 bg-primary/60" aria-hidden="true" />
      <h1 class="titulo mt-8 max-w-xl text-balance text-3xl sm:text-5xl">
        Uma noite, um telão e nenhuma parcial antes da hora
      </h1>
      <p class="mt-5 max-w-md text-pretty text-muted">
        A premiação anual da turma. O voto é secreto e o envelope só abre na festa.
      </p>

      <UButton
        v-if="aoVivo"
        to="/live"
        size="xl"
        class="mt-10"
        trailing-icon="i-lucide-arrow-right"
      >
        <span class="me-1 inline-block size-2 rounded-full bg-error" aria-hidden="true" />
        Ao vivo agora: {{ tela?.categoria }}
      </UButton>
      <UButton
        v-else
        to="/live"
        size="xl"
        color="neutral"
        variant="outline"
        class="mt-10"
      >
        Abrir o telão
      </UButton>

      <figure class="relative mt-16 w-full sm:mt-20">
        <!-- O envelope lacrado pousado no canto do telão, prestes a ser aberto. -->
        <div class="pointer-events-none absolute -top-10 right-2 z-10 w-32 rotate-[-7deg] sm:-top-16 sm:-right-6 sm:w-52">
          <EnvelopeLacrado />
        </div>
        <div class="@container flex aspect-video items-center overflow-hidden rounded-sm border border-default bg-black">
          <TelaoPasso :tela="telao" />
        </div>
        <figcaption class="mt-3 text-xs text-dimmed">
          {{ aoVivo ? 'O telão agora' : 'Exemplo: o telão abrindo uma categoria' }}
        </figcaption>
      </figure>
    </section>

    <!-- O programa da noite, como num playbill. -->
    <section aria-labelledby="programa" class="mt-20 border-t border-default pt-16">
      <h2 id="programa" class="titulo text-4xl">
        O programa
      </h2>
      <ol class="mt-10 divide-y divide-default">
        <li
          v-for="ato in ATOS"
          :key="ato.n"
          class="grid gap-x-8 gap-y-2 py-8 sm:grid-cols-[4rem_12rem_1fr] sm:items-baseline"
        >
          <span class="ano text-3xl" aria-hidden="true">{{ ato.n }}</span>
          <h3 class="titulo text-2xl">
            {{ ato.titulo }}
          </h3>
          <p class="text-pretty text-muted">
            {{ ato.texto }}
          </p>
        </li>
      </ol>
    </section>

    <!-- O que a noite já revelou; só o que foi gravado, nunca parcial. -->
    <section aria-labelledby="revelados" class="mt-20 border-t border-default pt-16">
      <div class="flex items-baseline justify-between gap-4">
        <h2 id="revelados" class="titulo text-4xl">
          Os vencedores
        </h2>
        <span v-if="reveladas?.length" class="text-sm text-muted">
          {{ reveladas.length }} {{ reveladas.length === 1 ? 'categoria revelada' : 'categorias reveladas' }}
        </span>
      </div>

      <ul v-if="reveladas?.length" class="mt-10 divide-y divide-default">
        <li
          v-for="r in reveladas"
          :key="r.categoria"
          class="flex flex-col gap-1 py-5 sm:flex-row sm:items-baseline sm:justify-between sm:gap-8"
        >
          <span class="text-sm text-muted">{{ r.categoria }}</span>
          <span class="titulo text-2xl sm:text-end">{{ nomes(r) }}</span>
        </li>
      </ul>
      <p v-else class="mt-8 max-w-md text-muted">
        Nenhum envelope foi aberto ainda. Os vencedores aparecem aqui conforme a noite avança.
      </p>
    </section>

    <footer class="mt-24 flex flex-col gap-3 border-t border-default pt-8 text-sm text-dimmed sm:flex-row sm:justify-between">
      <p>Recebeu um link do host? Ele é a sua cédula.</p>
      <a
        href="https://github.com/pySandu/pysandu-awards/blob/main/docs/privacidade.md"
        target="_blank"
        rel="noopener noreferrer"
        class="underline underline-offset-2 hover:text-muted"
      >Como tratamos seus dados</a>
    </footer>
  </div>
</template>
