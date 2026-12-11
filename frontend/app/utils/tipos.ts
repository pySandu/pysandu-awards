// Espelha as respostas da API (backend/src/backend/admin.py, votacao.py e cerimonia.py).
export type Estado = 'nao_aberta' | 'aberta' | 'fechada'

export interface Edicao { id: number, ano: number, encerrada: boolean }
export interface Pessoa { id: number, nome: string }
export interface Indicado { id: number, nome: string, pessoa_id: number | null }
export interface Categoria {
  id: number
  nome: string
  estado: Estado
  texto_livre: boolean
  grupo: boolean
  ballon_dor: boolean
  indicados: Indicado[]
}
export interface Votante { id: number, pessoa_id: number, nome: string, tem_link: boolean }
export interface EdicaoDetalhe extends Edicao { categorias: Categoria[], votantes: Votante[] }
export interface Link { votante_id: number, nome: string, token: string }

/** Top 3 em ordem (3, 2 e 1 ponto) ou, em texto livre, a resposta. */
export interface Voto { indicados: number[], texto: string | null }
export interface CategoriaCedula {
  id: number
  nome: string
  texto_livre: boolean
  indicados: { id: number, nome: string }[]
  voto: Voto | null
}
export interface DesempateCedula {
  categoria: string
  indicados: { id: number, nome: string }[]
  voto: number | null
}
export interface Cedula {
  ano: number
  nome: string
  categorias: CategoriaCedula[]
  desempate: DesempateCedula | null
}

export type Passo = 'categoria' | 'indicados' | 'empate' | 'vencedor'
export interface Vencedor { nome: string, vitorias: number | null }
/** Categoria já revelada (público, /resultados). */
export interface ResultadoOut { categoria: string, vencedores: Vencedor[], revelado_em: string }
/** O que o telão mostra agora (público). */
export interface Tela {
  ano: number | null
  passo: Passo | null
  categoria: string | null
  ballon_dor: boolean
  indicados: string[]
  empatados: string[]
  vencedores: Vencedor[]
  /** Top 3 com o percentual dos pontos; só no passo do vencedor. */
  podio: { nome: string, pct: number }[]
}
/** Live Control: a mesma tela, mais o progresso da noite. */
export interface Controle {
  edicao_id: number
  revelando_id: number | null
  passo: Passo | null
  tela: Tela
  reveladas: number
  total: number
  pendentes: { id: number, nome: string, aberta: boolean }[]
  ballon_id: number
  ballon_liberado: boolean
  respostas: string[]
  votos_desempate: number | null
  /** Depois de voltar: a categoria já revelada que "Avançar" mostra de novo. */
  repetir: string | null
}

/** Mensagem da API (`detail`) quando é texto; senão, a mensagem padrão. */
export function mensagemDeErro(e: unknown, padrao = 'Algo deu errado. Tente de novo.') {
  const detail = (e as { data?: { detail?: unknown } })?.data?.detail
  return typeof detail === 'string' ? detail : padrao
}
