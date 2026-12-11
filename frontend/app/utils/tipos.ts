// Espelha as respostas da API (backend/src/backend/admin.py e votacao.py).
export type Estado = 'nao_aberta' | 'aberta' | 'fechada'

export interface Edicao { id: number, ano: number }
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

export interface Voto { indicado_id: number | null, texto: string | null }
export interface CategoriaCedula {
  id: number
  nome: string
  texto_livre: boolean
  indicados: { id: number, nome: string }[]
  voto: Voto | null
}
export interface Cedula { ano: number, nome: string, categorias: CategoriaCedula[] }

/** Mensagem da API (`detail`) quando é texto; senão, a mensagem padrão. */
export function mensagemDeErro(e: unknown, padrao = 'Algo deu errado. Tente de novo.') {
  const detail = (e as { data?: { detail?: unknown } })?.data?.detail
  return typeof detail === 'string' ? detail : padrao
}
