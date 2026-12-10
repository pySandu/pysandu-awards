# language: pt
@D3 @mvp
Funcionalidade: Live Control UI
  Como co-host
  Quero comandar cada passo da revelação
  Para conduzir a cerimônia com suspense (G11, E1)

  Contexto:
    # R20: a Live Control UI exige a senha de admin (cenários em d1-admin-ui.feature)
    Dado que o co-host entrou na Live Control UI com a senha de admin
    E o telão está exibindo a Live UI

  @R1
  Regra: Cada comando avança um passo: categoria, indicados, vencedor

    Cenário: Revelar uma categoria passo a passo
      Dado a categoria "Melhor meme" fechada, com votos e ainda não revelada
      Quando o co-host avança a revelação
      Então o telão mostra a categoria "Melhor meme"
      Quando o co-host avança a revelação
      Então o telão mostra os indicados de "Melhor meme"
      Quando o co-host avança a revelação
      Então o telão mostra o vencedor de "Melhor meme"

    Cenário: Iniciar a revelação de uma categoria ainda aberta
      Dado a categoria "Mico da noite" aberta
      Quando o co-host inicia a revelação de "Mico da noite"
      Então a votação de "Mico da noite" é fechada antes de o telão mostrar a categoria

  @R14
  Regra: O Ballon D'or é revelado por último, após todas as categorias

    Cenário: Ballon D'or bloqueado antes do fim
      Dado que 44 das 45 categorias foram reveladas
      Quando o co-host tenta revelar o Ballon D'or
      Então o comando é recusado
      E a Live Control UI indica a categoria que falta

    Cenário: Ballon D'or liberado ao final
      Dado que as 45 categorias foram reveladas
      Quando o co-host avança a revelação
      Então o telão mostra o Ballon D'or
