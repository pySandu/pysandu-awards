# language: pt
@D1 @mvp
Funcionalidade: Admin UI
  Como host
  Quero preparar e conduzir a edição pelo sistema
  Para não depender de planilha nem de slides (G3)

  Contexto:
    Dado que o host entrou na Admin UI com a senha de admin
    E a edição "2026" está cadastrada

  @R20
  Regra: Admin UI e Live Control UI exigem a senha de admin definida no deploy

    # E11: host e co-host não repassam a senha de admin
    Esquema do Cenário: Acesso sem a senha correta é negado
      Dado que ninguém está autenticado
      Quando alguém abre a <tela> informando <senha>
      Então o acesso é negado
      E nenhum dado da edição é exibido

      Exemplos:
        | tela              | senha            |
        | Admin UI          | nenhuma senha    |
        | Admin UI          | uma senha errada |
        | Live Control UI   | nenhuma senha    |
        | Live Control UI   | uma senha errada |

    Cenário: Link de amigo não dá acesso à Admin UI
      Quando "Ana" abre a Admin UI usando o token do seu link de votação
      Então o acesso é negado

  @R8
  Regra: A Admin UI cadastra edição, categorias, pessoas e indicados

    Cenário: Cadastrar categoria com indicados-pessoa
      Dado as pessoas "Ana", "Bruno" e "Caio" cadastradas
      Quando o host cria a categoria "Melhor meme" com os indicados "Bruno" e "Caio"
      Então a edição "2026" passa a ter a categoria "Melhor meme" com 2 indicados

    Cenário: Cadastrar categoria aberta a todo o grupo
      Dado "Ana", "Bruno" e "Caio" votantes da edição "2026"
      Quando o host cria a categoria "Mais atrasado" para todo o grupo
      Então os indicados de "Mais atrasado" são "Ana", "Bruno" e "Caio"
      E quem passar a votar na edição também vira indicado em "Mais atrasado"

    Cenário: Cadastrar indicado que não é pessoa
      Quando o host cria a categoria "Momento do ano" com o indicado "Churrasco de março"
      Então "Churrasco de março" é salvo como indicado sem vínculo com pessoa

  @R9
  Regra: Cada amigo votante recebe um link com token próprio

    Cenário: Gerar os links da edição
      Dado 26 amigos votantes cadastrados na edição "2026"
      Quando o host gera os links de votação
      Então existem exatamente 26 links, um por amigo
      E nenhum token se repete
      E o sistema guarda apenas o hash de cada token

  @R7
  Regra: Reemitir o token de um amigo invalida o anterior e mantém os votos já dados

    Cenário: Link de um amigo vazou
      Dado que "Ana" votou em "Bruno" na categoria "Melhor meme" pelo link antigo
      Quando o host reemite o link de "Ana"
      Então o link antigo de "Ana" é recusado
      E pelo link novo "Ana" vê seu voto em "Bruno" na categoria "Melhor meme"

  @R10
  Regra: O host abre e fecha a votação de cada categoria, antes e durante a cerimônia

    Cenário: Fechar uma categoria
      Dado a categoria "Melhor meme" aberta
      Quando o host fecha a categoria "Melhor meme"
      Então novos votos em "Melhor meme" são recusados

    Cenário: Abrir uma categoria durante a cerimônia
      Dado que a cerimônia já começou
      E a categoria "Mico da noite" ainda não foi aberta
      Quando o host abre a categoria "Mico da noite"
      Então os amigos votantes passam a ver "Mico da noite" na cédula
