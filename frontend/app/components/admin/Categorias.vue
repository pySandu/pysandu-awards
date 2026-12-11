<script setup lang="ts">
import { mensagemDeErro, type Categoria, type EdicaoDetalhe, type Estado, type Pessoa } from '~/utils/tipos'

const props = defineProps<{ detalhe: EdicaoDetalhe, pessoas: Pessoa[] }>()
const emit = defineEmits<{ mudou: [] }>()
const { adminFetch } = useAdminSession()
const toast = useToast()

const ESTADOS: Record<Estado, { rotulo: string, cor: 'neutral' | 'primary' | 'warning' }> = {
  nao_aberta: { rotulo: 'Não aberta', cor: 'neutral' },
  aberta: { rotulo: 'Votação aberta', cor: 'primary' },
  fechada: { rotulo: 'Fechada', cor: 'warning' }
}

const nome = ref('')
type Tipo = 'grupo' | 'indicados' | 'texto'
const TIPOS = [
  { value: 'grupo', label: 'Todo o grupo', description: 'Cada um vota em qualquer votante da edição, menos em si mesmo.' },
  { value: 'indicados', label: 'Indicados escolhidos', description: 'Você define as opções: pessoas ou coisas.' },
  { value: 'texto', label: 'Resposta escrita', description: 'Os amigos escrevem; você escolhe a vencedora.' }
]
const tipo = ref<Tipo>('grupo')
const pessoasIndicadas = ref<number[]>([])
const outros = ref<string[]>([])
const outroNome = ref('')
const salvando = ref(false)

function adicionarOutro() {
  const n = outroNome.value.trim()
  if (n && !outros.value.includes(n)) outros.value.push(n)
  outroNome.value = ''
}

async function acao(fn: () => Promise<unknown>, sucesso?: string) {
  try {
    await fn()
    if (sucesso) toast.add({ title: sucesso, color: 'success' })
    emit('mudou')
  } catch (e) {
    toast.add({ title: mensagemDeErro(e), color: 'error' })
  }
}

async function criar() {
  salvando.value = true
  const indicados = tipo.value !== 'indicados'
    ? []
    : [...pessoasIndicadas.value.map(pessoa_id => ({ pessoa_id })), ...outros.value.map(n => ({ nome: n }))]
  await acao(async () => {
    await adminFetch(`/admin/edicoes/${props.detalhe.id}/categorias`, {
      method: 'POST',
      body: { nome: nome.value, grupo: tipo.value === 'grupo', texto_livre: tipo.value === 'texto', indicados }
    })
    nome.value = ''
    pessoasIndicadas.value = []
    outros.value = []
  }, `Categoria “${nome.value}” criada`)
  salvando.value = false
}

const mudarEstado = (c: Categoria, estado: Estado) =>
  acao(() => adminFetch(`/admin/categorias/${c.id}`, { method: 'PATCH', body: { estado } }),
    estado === 'aberta' ? `“${c.nome}” aberta para votos` : `“${c.nome}” fechada`)

const novoIndicado = reactive({ pessoa_id: undefined as number | undefined, nome: '' })

function adicionarIndicado(c: Categoria) {
  const body = novoIndicado.pessoa_id ? { pessoa_id: novoIndicado.pessoa_id } : { nome: novoIndicado.nome }
  novoIndicado.pessoa_id = undefined
  novoIndicado.nome = ''
  return acao(() => adminFetch(`/admin/categorias/${c.id}/indicados`, { method: 'POST', body }))
}

const removerIndicado = (id: number, nome: string) =>
  acao(() => adminFetch(`/admin/indicados/${id}`, { method: 'DELETE' }), `${nome} saiu da categoria`)

const apagar = (c: Categoria) =>
  acao(() => adminFetch(`/admin/categorias/${c.id}`, { method: 'DELETE' }), `“${c.nome}” apagada`)

// Ordem da cédula e da revelação; o Ballon D'or fica sempre por último.
const votaveis = computed(() => props.detalhe.categorias.filter(c => !c.ballon_dor))

// Digita a posição (1 = primeira) e a categoria vai direto para lá; as outras abrem espaço.
function moverPara(c: Categoria, e: Event) {
  const campo = e.target as HTMLInputElement
  const ids = votaveis.value.map(x => x.id)
  const de = ids.indexOf(c.id)
  const para = Math.min(Math.max(Math.round(campo.valueAsNumber), 1), ids.length) - 1
  // Volta ao número atual; se a API aceitar, a recarga mostra a posição nova.
  campo.value = String(de + 1)
  if (Number.isNaN(para) || para === de) return
  ids.splice(de, 1)
  ids.splice(para, 0, c.id)
  return acao(() => adminFetch(`/admin/edicoes/${props.detalhe.id}/ordem`, { method: 'PUT', body: { categorias: ids } }))
}

const podeCriar = computed(() =>
  nome.value.trim() && (tipo.value !== 'indicados' || pessoasIndicadas.value.length + outros.value.length > 0))
</script>

<template>
  <div class="grid gap-12 lg:grid-cols-[1fr_20rem]">
    <ol class="divide-y divide-default">
      <li v-for="c in detalhe.categorias" :key="c.id" class="py-5">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div class="min-w-0">
            <h3 class="titulo text-2xl" :class="{ 'text-primary': c.ballon_dor }">
              {{ c.nome }}
            </h3>
            <p class="mt-1 text-sm text-muted">
              <template v-if="c.ballon_dor">
                Vai para quem venceu mais categorias. Revelado por último.
              </template>
              <template v-else-if="c.grupo">
                Todo o grupo, menos quem vota: {{ c.indicados.length }} {{ c.indicados.length === 1 ? 'pessoa' : 'pessoas' }}
              </template>
              <template v-else-if="c.texto_livre">
                Resposta escrita. Você escolhe a vencedora.
              </template>
            </p>
            <div v-if="!c.ballon_dor && !c.texto_livre && !c.grupo" class="mt-2 flex flex-wrap items-center gap-2">
              <span
                v-for="i in c.indicados"
                :key="i.id"
                class="inline-flex items-center gap-1 rounded-sm border border-default py-0.5 ps-2 text-sm"
              >
                {{ i.nome }}
                <UButton
                  icon="i-lucide-x"
                  size="xs"
                  color="neutral"
                  variant="link"
                  :aria-label="`Tirar ${i.nome} de ${c.nome}`"
                  @click="removerIndicado(i.id, i.nome)"
                />
              </span>
              <UPopover>
                <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-plus">
                  Indicado
                </UButton>
                <template #content>
                  <form class="flex w-72 flex-col gap-3 p-4" @submit.prevent="adicionarIndicado(c)">
                    <USelectMenu
                      v-model="novoIndicado.pessoa_id"
                      :items="pessoas"
                      value-key="id"
                      label-key="nome"
                      placeholder="Pessoa do cadastro"
                      aria-label="Pessoa do cadastro"
                      :disabled="!!novoIndicado.nome"
                    />
                    <UInput
                      v-model="novoIndicado.nome"
                      placeholder="Ou algo que não é pessoa"
                      aria-label="Indicado que não é pessoa"
                      :disabled="!!novoIndicado.pessoa_id"
                    />
                    <UButton type="submit" block :disabled="!novoIndicado.pessoa_id && !novoIndicado.nome.trim()">
                      Adicionar indicado
                    </UButton>
                  </form>
                </template>
              </UPopover>
            </div>
          </div>
          <div v-if="!c.ballon_dor" class="flex shrink-0 items-center gap-2">
            <UInput
              type="number"
              :model-value="votaveis.indexOf(c) + 1"
              :min="1"
              :max="votaveis.length"
              size="sm"
              class="w-16"
              :ui="{ base: 'tabular-nums text-center' }"
              :aria-label="`Posição de ${c.nome} na cédula e na revelação`"
              @change="(e: Event) => moverPara(c, e)"
            />
            <UBadge :color="ESTADOS[c.estado].cor" variant="subtle">
              {{ ESTADOS[c.estado].rotulo }}
            </UBadge>
            <UButton
              v-if="c.estado !== 'aberta'"
              size="sm"
              variant="outline"
              @click="mudarEstado(c, 'aberta')"
            >
              Abrir votação
            </UButton>
            <UButton
              v-else
              size="sm"
              color="neutral"
              variant="outline"
              @click="mudarEstado(c, 'fechada')"
            >
              Fechar votação
            </UButton>
            <UButton
              icon="i-lucide-trash-2"
              size="sm"
              color="error"
              variant="ghost"
              :aria-label="`Apagar a categoria ${c.nome}`"
              @click="apagar(c)"
            />
          </div>
        </div>
      </li>
    </ol>

    <form class="flex flex-col gap-4 self-start border-t border-primary/40 pt-6" @submit.prevent="criar">
      <h3 class="titulo text-xl">
        Nova categoria
      </h3>
      <UFormField label="Nome" required>
        <UInput v-model="nome" placeholder="Melhor jogador" class="w-full" />
      </UFormField>
      <URadioGroup v-model="tipo" :items="TIPOS" variant="card" legend="Quem pode ser votado" />
      <template v-if="tipo === 'indicados'">
        <UFormField label="Pessoas indicadas">
          <USelectMenu
            v-model="pessoasIndicadas"
            :items="pessoas"
            value-key="id"
            label-key="nome"
            multiple
            placeholder="Escolha do cadastro"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Indicado que não é pessoa" help="Ex.: Churrasco de março">
          <div class="flex gap-2">
            <UInput v-model="outroNome" class="w-full" @keydown.enter.prevent="adicionarOutro" />
            <UButton color="neutral" variant="outline" @click="adicionarOutro">
              Adicionar
            </UButton>
          </div>
        </UFormField>
        <div v-if="outros.length" class="flex flex-wrap gap-2">
          <UBadge
            v-for="o in outros"
            :key="o"
            color="neutral"
            variant="outline"
            :label="o"
            trailing-icon="i-lucide-x"
            class="cursor-pointer"
            role="button"
            :aria-label="`Remover ${o}`"
            @click="outros = outros.filter(x => x !== o)"
          />
        </div>
      </template>
      <UButton type="submit" block :loading="salvando" :disabled="!podeCriar">
        Criar categoria
      </UButton>
    </form>
  </div>
</template>
