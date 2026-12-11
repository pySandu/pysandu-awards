# Roteiro da cerimônia

Para o host (prepara a edição) e o co-host (comanda a revelação). Telas:
- `/admin`: preparar a edição.
- `/live-control`: comandar a revelação.
- `/live`: telão.
- Links `/vote/...`: cédulas dos amigos.

> **Revisão pendente:** host e co-host precisam revisar este roteiro antes da edição (#24).

## Semanas antes (host)

1. **Criar a edição** em `/admin` com o ano. O Ballon D'or já vem criado.
2. **Cadastrar as categorias:**
   - *Todo o grupo* (padrão): vale qualquer amigo, menos o próprio votante.
   - *Indicados escolhidos*: só os nomes que você escolher.
   - *Resposta escrita*: cada amigo escreve, e você escolhe a resposta vencedora na hora.
3. **Adicionar os votantes** na aba Votantes (todo o grupo que vota).
4. **Gerar os links:**
   - Clique em *Gerar N links*.
   - Copie cada link e mande **no privado** de cada amigo, não no grupo.
   - O link é a senha do amigo: quem tiver o link vota por ele.
5. **Abrir as categorias** quando a votação começar. Dá para abrir uma categoria surpresa durante a festa.
6. **Combinar a senha de admin** só com o co-host. Ninguém mais recebe a senha.

## No dia, 1 hora antes

1. **Acordar a API.** O plano gratuito do Render dorme quando fica parado.
   - No GitHub, abra *Actions › Acordar API › Run workflow*, com 5 horas.
   - O passo *Acordar e conferir* precisa ficar verde.
   - Pelo terminal: `gh workflow run acordar-api.yml -f horas=5`.
2. **Ligar o telão:**
   - No notebook do telão, abra o endereço do site seguido de `/live` e aperte F11 (tela cheia).
   - O telão mostra o ano da edição.
   - Se aparecer um ponto vermelho no canto, está sem conexão: confira a internet.
3. **Testar o Live Control.**
   - No celular ou notebook do co-host, abra `/live-control` e entre com a senha.
   - A prévia precisa mostrar o mesmo que o telão.
   - **Não aperte o botão principal antes da hora:** ele já começa a revelação.
4. **Conferir a internet do local:**
   - O telão e os celulares dos amigos (para o desempate) precisam de internet.
   - Tenha o 4G de alguém como reserva.

## Durante a revelação (co-host)

- **O botão principal avança um passo:** categoria, depois indicados, depois vencedor. O texto do botão diz o que vai acontecer.
- **Revelar fora de ordem:** use *Revelar* na lista ao lado.
- **Categoria ainda aberta:** a votação dela fecha sozinha ao começar a revelação.
- **Resposta escrita:**
  1. As respostas aparecem no Live Control.
  2. Marque uma ou mais (mais de uma divide o prêmio).
  3. Aperte *Revelar as respostas escolhidas*.
- **Empate:**
  1. O telão anuncia o empate.
  2. Peça para todo mundo abrir o link da cédula no celular: o desempate aparece no topo, em poucos segundos.
  3. O Live Control mostra quantos votos chegaram.
  4. Quando parar de subir, aperte *Fechar o desempate e revelar*.
  5. Se empatar de novo, os empatados dividem o prêmio.
- **Ballon D'or:** só libera depois de todas as outras categorias. A lista ao lado mostra o que falta. Depois dele, o telão fica no Ballon D'or até o fim.

## Se algo der errado

| Problema | O que fazer |
|----------|-------------|
| O link de um amigo vazou | `/admin` › Votantes › *Reemitir link* no nome dele. O link antigo para na hora; mande o novo no privado. Os votos já dados continuam valendo. |
| O telão travou ou caiu | Recarregue `/live` (F5). Ele volta sozinho no passo atual. |
| O telão perdeu a internet | Ao voltar a conexão, ele se atualiza sozinho. Se não voltar em 1 minuto, recarregue. |
| A API demora a responder | Rode de novo o *Acordar API*. O primeiro acesso depois de dormir leva cerca de 1 minuto. |
| O botão diz que "a revelação já tinha avançado" | Alguém apertou duas vezes ou em outra tela. A tela atualiza; confira a prévia e siga. |
| A senha de admin vazou | Troque `ADMIN_PASSWORD` no painel do Render. Todos saem e precisam entrar de novo. |

## Depois da festa (host)

1. **Encerrar a edição** em `/admin` › Encerramento. Os links param de funcionar e nada é apagado.
2. **Anonimizar os votos** na mesma aba. Cada voto deixa de ficar ligado ao link de quem votou, e os resultados continuam. Detalhes em [privacidade.md](privacidade.md).
3. **Pare o *Acordar API*** se ainda estiver rodando: *Actions › execução › Cancel*.
