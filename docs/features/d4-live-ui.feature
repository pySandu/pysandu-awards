# language: pt
@D4 @mvp
Funcionalidade: Live UI no telão
  Como convidado ou amigo na plateia
  Quero acompanhar a revelação no telão
  Para viver o suspense ao vivo (G1)

  # DA4: o telão exibe um navegador em tela cheia
  # DA5: o local tem internet
  # E4: o dono do local mantém o telão conectado e ligado
  Contexto:
    Dado que o telão está exibindo a Live UI em tela cheia

  @R1
  Regra: O telão acompanha os comandos do co-host sem ninguém mexer no notebook

    Cenário: Telão atualiza sozinho
      Quando o co-host avança para os indicados de "Melhor meme"
      Então o telão passa a mostrar os indicados de "Melhor meme" sem ser recarregado

    Cenário: Telão volta após queda de conexão
      Dado que o telão perdeu a conexão durante a revelação de "Melhor meme"
      Quando a conexão volta
      Então o telão mostra o passo atual da revelação

  @R14
  Regra: O Ballon D'or é o último passo exibido

    Cenário: Encerramento da cerimônia
      Dado que o Ballon D'or foi revelado
      Quando o co-host avança a revelação
      Então o telão continua mostrando o Ballon D'or
