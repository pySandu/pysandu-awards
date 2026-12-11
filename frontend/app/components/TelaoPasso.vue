<script setup lang="ts">
import type { Tela } from '~/utils/tipos'

// Um passo da revelação, para ler de longe no telão (e em miniatura no Live Control).
const props = defineProps<{ tela: Tela }>()
const chave = computed(() => `${props.tela.categoria}-${props.tela.passo}`)
// Respostas de texto livre chegam a 280 caracteres: o corpo diminui para caber no telão.
const tamanho = computed(() => {
  const n = props.tela.vencedores.reduce((t, v) => t + v.nome.length, 0)
  if (n > 320) return 'text-[2.2cqw] leading-snug!'
  if (n > 120) return 'text-[3.2cqw] leading-snug!'
  if (n > 40) return 'text-[5cqw] leading-tight!'
  return props.tela.vencedores.length > 2 ? 'text-[6cqw]' : 'text-[10cqw]'
})
const nomes = (l: string[]) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l.at(-1)}` : l[0])
</script>

<template>
  <Transition name="passo" mode="out-in">
    <div :key="chave" class="telao flex w-full flex-col items-center px-[6cqw] text-center">
      <template v-if="!tela.passo">
        <p class="text-[2.4cqw] text-muted">
          pySandu Awards
        </p>
        <p class="ano mt-[1cqw] text-[16cqw]">
          {{ tela.ano }}
        </p>
      </template>

      <template v-else>
        <p class="text-[1.8cqw] text-muted">
          pySandu Awards {{ tela.ano }}
        </p>
        <h1
          class="titulo mt-[1.5cqw] text-balance"
          :class="tela.passo === 'categoria' ? 'text-[8cqw]' : 'text-[4cqw] text-toned'"
        >
          {{ tela.categoria }}
        </h1>

        <ul v-if="tela.passo === 'indicados'" class="mt-[4cqw] flex flex-col gap-[1.2cqw]">
          <li v-for="(n, i) in tela.indicados" :key="n" class="indicado titulo text-[4.6cqw]" :style="{ '--i': i }">
            {{ n }}
          </li>
        </ul>

        <template v-else-if="tela.passo === 'empate'">
          <p class="ano mt-[4cqw] text-[9cqw]">
            Empate
          </p>
          <p class="titulo mt-[2cqw] text-[4.6cqw]">
            {{ nomes(tela.empatados) }}
          </p>
          <p class="mt-[3cqw] text-[2.2cqw] text-muted">
            Desempate aberto: votem pelo link da cédula, no celular
          </p>
        </template>

        <div v-else-if="tela.passo === 'vencedor'" class="vencedor mt-[4cqw]">
          <p
            v-for="v in tela.vencedores"
            :key="v.nome"
            class="ano mx-auto max-w-[80cqw] text-balance not-italic [&+&]:mt-[2cqw]"
            :class="tamanho"
          >
            {{ v.nome }}
          </p>
          <p v-if="tela.ballon_dor && tela.vencedores[0]?.vitorias" class="mt-[2cqw] text-[2.4cqw] text-toned">
            {{ tela.vencedores[0].vitorias === 1 ? '1 categoria vencida' : `${tela.vencedores[0].vitorias} categorias vencidas` }} na noite
          </p>
          <!-- O pódio entra depois do nome: a parte de cada um nos pontos da categoria. -->
          <div v-if="tela.podio.length" class="podio mx-auto mt-[5cqw] w-[52cqw] text-start">
            <p class="text-[1.6cqw] text-dimmed">
              Pontos da categoria
            </p>
            <ol class="mt-[1.6cqw] flex flex-col gap-[1.6cqw]">
              <li v-for="(f, i) in tela.podio" :key="f.nome" class="flex flex-col gap-[0.6cqw]">
                <span class="flex items-baseline justify-between gap-[2cqw] text-[2.2cqw]">
                  <span :class="i === 0 ? 'text-highlighted' : 'text-toned'">{{ f.nome }}</span>
                  <span class="tabular-nums" :class="i === 0 ? 'text-primary' : 'text-muted'">{{ f.pct }}%</span>
                </span>
                <span class="block h-[0.3cqw] bg-accented">
                  <span
                    class="barra block h-full origin-left"
                    :class="i === 0 ? 'bg-primary' : 'bg-(--ui-text-dimmed)'"
                    :style="{ width: `${f.pct}%`, '--i': i }"
                  />
                </span>
              </li>
            </ol>
          </div>
        </div>
      </template>
    </div>
  </Transition>
</template>

<style scoped>
.passo-enter-active,
.passo-leave-active {
  transition: opacity 0.6s ease;
}
.passo-enter-from,
.passo-leave-to {
  opacity: 0;
}

/* Indicados entram um a um. */
.indicado {
  animation: surge 0.7s ease both;
  animation-delay: calc(var(--i) * 0.45s + 0.3s);
}

/* O único momento de espetáculo: o nome do vencedor. */
.vencedor {
  animation: revela 1.8s cubic-bezier(0.2, 0.7, 0.1, 1) both 0.4s;
}

/* Depois do nome, o pódio aparece e as barras crescem da esquerda. */
.podio {
  animation: surge 0.7s ease both 2.4s;
}

.barra {
  animation: cresce 0.9s cubic-bezier(0.2, 0.7, 0.1, 1) both;
  animation-delay: calc(var(--i) * 0.15s + 2.7s);
}

@keyframes cresce {
  from { transform: scaleX(0); }
}

@keyframes surge {
  from { opacity: 0; transform: translateY(0.4em); }
}
@keyframes revela {
  from { opacity: 0; letter-spacing: 0.2em; filter: blur(8px); }
}

@media (prefers-reduced-motion: reduce) {
  .indicado,
  .vencedor,
  .podio,
  .barra {
    animation: none;
  }
}
</style>
