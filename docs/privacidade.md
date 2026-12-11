# Privacidade e dados pessoais (LGPD)

O pySandu Awards é a premiação anual de um grupo de amigos. Este documento diz que dados o sistema guarda, para quê, por quanto tempo e como pedir a remoção.

> **Revisão pendente:** o host precisa revisar este texto antes da edição (#23).

## A LGPD se aplica?

A premiação é feita por pessoas físicas, entre amigos, sem fins econômicos. Nesse caso a LGPD não se aplica (art. 4º, I). Mesmo assim, o sistema segue as boas práticas da lei: guarda só o necessário, protege o voto e permite pedir a remoção.

## Que dados são guardados

| Dado | Onde | Para quê |
|------|------|----------|
| Nome de cada pessoa do grupo | `pessoa` | Aparecer como votante e como indicado em todas as edições |
| Nome de indicados que não são pessoas (ex.: "Churrasco de março") | `indicado` | Aparecer na cédula e no telão |
| Quem vota em cada edição | `votante` | Gerar um link de votação por amigo |
| Hash SHA-256 do link de votação | `votante`, `voto`, `voto_desempate` | Reconhecer o link sem guardar o link em si |
| Em quem cada link votou, ou a resposta escrita | `voto`, `voto_desempate` | Apurar o resultado |
| Vencedores revelados, com data e hora | `resultado` | Histórico da premiação |

O sistema **não** guarda o link em texto puro, e-mail, telefone ou endereço IP em tabela própria. As respostas escritas são texto livre: não escreva nelas dados de terceiros que não queira ver no telão.

## Quem vê o quê

- **Ninguém vê em quem um amigo votou.** O voto fica ligado só ao hash do link, e nenhuma tela ou API mostra votos individuais.
- **Host e co-host** acessam a Admin UI e a Live Control UI com a senha de admin. Eles veem nomes, categorias e quem tem link, mas não veem votos nem contagens antes da revelação.
- **Equipe dev:** por combinado, ninguém consulta os votos direto no banco antes da cerimônia.
- **Plateia:** o telão mostra só o que o co-host revela.

## Onde os dados ficam

- **Banco de dados:** Neon (Postgres).
- **API:** Render.
- **Site:** Vercel.

Os três usam planos gratuitos. O link de votação vai num header da requisição, nunca na URL, para não aparecer em logs de acesso.

## Por quanto tempo

- **Nomes e resultados:** ficam guardados para o histórico das edições.
- **Ligação entre o voto e o link:** depois da cerimônia, o host encerra a edição e os links param de funcionar. Em seguida, o host **anonimiza os votos**: cada voto deixa de ter o hash do link, e as contagens e os resultados continuam.

## Como pedir a remoção dos seus dados

Fale com o host do grupo.

- **Seu nome:** o host pode trocá-lo por um apelido neutro (ex.: "Amigo 1") na aba Pessoas. A troca vale para todas as edições e indicações.
- **Seu cadastro inteiro:** o host pode removê-lo na mesma aba, se você não participou de nenhuma edição.
- **Se você já participou de alguma edição:** a equipe dev pode apagar os registros a pedido do host.
- **Uma resposta escrita sua:** a equipe dev também pode apagá-la a pedido do host.
