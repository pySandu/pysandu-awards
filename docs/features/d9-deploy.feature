# language: pt
@D9 @mvp @ops
Funcionalidade: Deploy em tier gratuito
  Como equipe dev
  Queremos o sistema no ar sem custo
  Para atender a edição sem gastar com infraestrutura (S1, G14)

  # DA6: uma edição por ano, ~26 votantes e ~45 categorias
  # DA10: o tier gratuito aguenta ~30 acessos simultâneos

  @E9
  Regra: Frontend, backend e Postgres rodam apenas em tiers gratuitos

    Cenário: Custo zero
      Quando a infraestrutura da edição é revisada
      Então nenhum serviço usado gera cobrança

  @E3
  Regra: O sistema fica no ar durante a cerimônia

    Cenário: Ensaio de carga antes da cerimônia
      Dado o sistema publicado no tier gratuito
      Quando 30 acessos simultâneos votam e acompanham a Live UI
      Então todas as requisições são atendidas sem erro

    Cenário: Serviço acordado antes da cerimônia
      Dado que o tier gratuito suspende serviços ociosos
      Quando falta 1 hora para a cerimônia
      Então o backend já está ativo e respondendo
