# language: pt
@D2 @mvp
Funcionalidade: Voting UI mobile
  Como amigo votante
  Quero votar pelo celular a partir do meu link
  Para participar sem cadastro e no meu ritmo (G2, G31)

  # DA1: cada amigo tem celular com navegador e internet
  # DA8: quem abre o link é o dono do token
  # E5: o amigo não compartilha seu link
  Contexto:
    Dado que "Ana" tem um link pessoal válido
    E a categoria "Melhor meme" está aberta com os indicados "Bruno" e "Caio"

  @R11
  Regra: A votação não exige cadastro e cada voto é salvo na hora

    Cenário: Abrir o link sem cadastro
      Quando "Ana" abre seu link no celular
      Então ela vê as categorias abertas
      E não precisa criar conta nem informar senha

    Cenário: Voto salvo antes da próxima categoria
      Quando "Ana" vota em "Bruno" na categoria "Melhor meme"
      Então o voto de "Ana" em "Melhor meme" já está registrado

    Cenário: Retomar a votação depois
      Dado que "Ana" votou em 10 das 45 categorias e fechou o navegador
      Quando "Ana" abre seu link de novo
      Então ela vê as 10 categorias já votadas marcadas
      E pode votar nas 35 restantes

  @R4
  Regra: O voto exige token válido e categoria aberta; um novo voto substitui o anterior

    Cenário: Trocar o voto
      Dado que "Ana" votou em "Bruno" na categoria "Melhor meme"
      Quando "Ana" vota em "Caio" na categoria "Melhor meme"
      Então "Ana" tem exatamente 1 voto em "Melhor meme", para "Caio"

    Esquema do Cenário: Voto recusado
      Dado <situação>
      Quando é enviado um voto para "Bruno" na categoria "Melhor meme"
      Então o voto é recusado
      E nenhuma contagem é alterada

      Exemplos:
        | situação                                      |
        | um token que não existe                       |
        | o link antigo de "Ana", já reemitido          |
        | que a categoria "Melhor meme" está fechada    |

  @R5
  Regra: A cédula não oferece o próprio amigo como opção

    # DA3: o indicado-pessoa que vota está ligado ao mesmo cadastro do amigo votante
    Cenário: Amigo indicado não vê a si mesmo
      Dado a categoria "Mais atrasado" aberta com os indicados "Ana" e "Bruno"
      Quando "Ana" abre a categoria "Mais atrasado"
      Então só "Bruno" aparece como opção

    Cenário: Categoria do grupo sem o próprio amigo
      Dado a categoria "Rei do rolê" aberta a todo o grupo, com os votantes "Ana", "Bruno" e "Caio"
      Quando "Ana" abre a categoria "Rei do rolê"
      Então só "Bruno" e "Caio" aparecem como opção

    Cenário: Autovoto enviado direto à API
      Dado a categoria "Mais atrasado" aberta com os indicados "Ana" e "Bruno"
      Quando é enviado um voto do token de "Ana" para "Ana"
      Então o voto é recusado
