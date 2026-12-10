# language: pt
@D8 @pos-mvp
Funcionalidade: Histórico anual
  Como host ou amigo
  Quero consultar os vencedores de edições anteriores
  Para relembrar o histórico do pySandu Awards (G4)

  @R19
  Regra: É possível consultar os vencedores de edições anteriores

    Cenário: Consultar uma edição passada
      Dado que a edição "2026" foi encerrada com "Bruno" vencedor de "Melhor meme"
      Quando alguém consulta o histórico da edição "2026"
      Então vê "Bruno" como vencedor de "Melhor meme"
      E vê o vencedor do Ballon D'or de "2026"

    Cenário: Edição em andamento não vaza pelo histórico
      Dado que a edição "2027" está em votação
      Quando alguém consulta o histórico
      Então a edição "2027" não aparece
