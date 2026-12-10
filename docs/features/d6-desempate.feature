# language: pt
@D6 @mvp
Funcionalidade: Votação de desempate ao vivo
  Como co-host e amigos votantes
  Queremos resolver empates durante a cerimônia
  Para que toda categoria tenha um vencedor revelado ao vivo (G13)

  # DA7: empates são raros e os amigos estão no local, com o celular
  # E2: os amigos presentes votam no desempate
  Contexto:
    Dado a categoria "Melhor meme" fechada com 3 votos para "Bruno", 3 para "Caio" e 1 para "Dani"

  @R3
  Regra: Em empate, abre-se uma votação relâmpago só com os empatados e o vencedor é revelado ao fechá-la; se empatar de novo, os empatados dividem o prêmio

    Cenário: Empate abre o desempate
      Quando o co-host avança para o vencedor de "Melhor meme"
      Então o telão anuncia empate entre "Bruno" e "Caio"
      E a Voting UI de cada amigo mostra o desempate de "Melhor meme" só com "Bruno" e "Caio"

    Cenário: Fechar o desempate revela o vencedor
      Dado que o desempate de "Melhor meme" recebeu 10 votos para "Bruno" e 7 para "Caio"
      Quando o co-host fecha o desempate
      Então o telão mostra "Bruno" como vencedor de "Melhor meme"

    Cenário: Empatado não vota em si mesmo no desempate
      Dado que o desempate de "Melhor meme" está aberto
      Quando "Bruno" abre o desempate
      Então só "Caio" aparece como opção

    Cenário: Desempate empatado divide o prêmio
      Dado que o desempate de "Melhor meme" recebeu 8 votos para "Bruno" e 8 para "Caio"
      Quando o co-host fecha o desempate
      Então o telão mostra "Bruno" e "Caio" como vencedores de "Melhor meme"
      E o resultado gravado de "Melhor meme" tem os dois vencedores
