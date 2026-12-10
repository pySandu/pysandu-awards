# language: pt
@D7 @mvp
Funcionalidade: Modelo de dados por edição
  Como equipe dev
  Queremos guardar cada edição de forma separada e permanente
  Para que o histórico anual possa ser montado sem migração (G4)

  # E8: o provedor Postgres retém os dados entre edições
  Contexto:
    Dado as edições "2026" e "2027" cadastradas

  @R15
  Regra: Toda categoria, indicado, voto e resultado pertence a uma edição

    Cenário: Edições não se misturam
      Dado a categoria "Melhor meme" na edição "2026" e na edição "2027"
      Quando são listadas as categorias da edição "2027"
      Então aparece só a "Melhor meme" de "2027", com seus próprios indicados e votos

  @R17
  Regra: A mesma pessoa mantém um único cadastro entre edições

    Cenário: Pessoa indicada em dois anos
      Dado que "Ana" foi indicada em "2026" e em "2027"
      Quando o host cadastra os indicados de "2027"
      Então "Ana" é escolhida do cadastro existente, sem criar outra pessoa
      E as vitórias de "Ana" nas duas edições aparecem no mesmo cadastro

  @R18
  Regra: Nada é apagado ao fim da edição; votos podem ser anonimizados mantendo os totais

    Cenário: Encerrar a edição não apaga dados
      Quando o host encerra a edição "2026"
      Então categorias, indicados, resultados e votos de "2026" continuam no banco

    Cenário: Anonimizar votos mantém os totais
      Dado que "Melhor meme" de "2026" teve 3 votos para "Bruno" e 1 para "Caio"
      Quando os votos da edição "2026" são anonimizados
      Então nenhum voto de "2026" continua ligado a um hash de token
      E "Melhor meme" de "2026" continua com 3 votos para "Bruno" e 1 para "Caio"
