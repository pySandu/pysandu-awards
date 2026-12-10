# language: pt
@D5 @mvp
Funcionalidade: Apuração e revelação (backend)
  Como grupo de amigos
  Queremos que o resultado só exista para nós no momento da revelação
  Para ter um resultado justo e sem vazamento (G12, G2, G15, G4)

  # E10: ninguém da equipe dev consulta os votos direto no banco antes da cerimônia
  Contexto:
    Dado a edição "2026"
    E a categoria "Melhor meme" fechada com 3 votos para "Bruno" e 1 para "Caio"

  @R2
  Regra: Nenhuma tela ou API mostra contagem ou vencedor antes do comando de revelação

    Esquema do Cenário: Ninguém vê parciais antes da revelação
      Dado que "Melhor meme" ainda não foi revelada
      Quando <quem> acessa <onde>
      Então não vê contagem de votos nem vencedor de "Melhor meme"

      Exemplos:
        | quem          | onde                    |
        | o host        | a Admin UI              |
        | o co-host     | a Live Control UI       |
        | "Ana"         | a Voting UI             |
        | qualquer um   | a API de resultados     |

    Cenário: Resultado disponível após a revelação
      Quando o co-host revela o vencedor de "Melhor meme"
      Então a API de resultados informa "Bruno" como vencedor de "Melhor meme"

  @R6
  Regra: O voto fica ligado só ao hash do token, e nenhuma tela ou API mostra quem votou em quem

    # DA9: o hash é unidirecional
    Cenário: Registro do voto sem identidade legível
      Quando "Ana" vota em "Bruno" na categoria "Melhor meme"
      Então o registro do voto contém o hash do token e o indicado
      E não contém o nome nem o token de "Ana"

    Cenário: Host não vê votos individuais
      Quando o host navega por toda a Admin UI
      Então nenhuma tela mostra em quem um amigo votou

  @R13
  Regra: O Ballon D'or vai para o indicado-pessoa com mais categorias vencidas; prêmio dividido conta uma vitória para cada

    # DA11: cada pessoa tem um único cadastro, usado em todas as categorias
    Cenário: Maior vencedor da noite
      Dado que "Bruno" venceu 5 categorias e "Ana" venceu 3
      Quando o Ballon D'or é apurado
      Então o vencedor do Ballon D'or é "Bruno"

    Cenário: Indicado que não é pessoa não concorre
      Dado que "Churrasco de março" venceu 6 categorias e "Bruno" venceu 5
      Quando o Ballon D'or é apurado
      Então o vencedor do Ballon D'or é "Bruno"

    Cenário: Prêmio dividido conta uma vitória para cada vencedor
      Dado que "Bruno" venceu 4 categorias sozinho e dividiu "Melhor meme" com "Caio"
      E "Ana" venceu 4 categorias
      Quando o Ballon D'or é apurado
      Então o vencedor do Ballon D'or é "Bruno" com 5 categorias

    Cenário: Empate no Ballon D'or vai para o desempate ao vivo
      Dado que "Bruno" e "Ana" venceram 5 categorias cada
      Quando o Ballon D'or é apurado
      Então é aberta uma votação de desempate só entre "Bruno" e "Ana"

  @R16
  Regra: Vencedor, desempate e Ballon D'or são gravados no momento da revelação

    Cenário: Resultado gravado na revelação
      Quando o co-host revela o vencedor de "Melhor meme"
      Então o resultado "Bruno" fica gravado na edição "2026" com data e hora da revelação

    Cenário: Resultado gravado não é recalculado
      Dado que "Bruno" foi revelado vencedor de "Melhor meme"
      Quando os votos de "Melhor meme" são anonimizados
      Então o vencedor gravado de "Melhor meme" continua sendo "Bruno"
