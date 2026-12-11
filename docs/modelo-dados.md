# Modelo de dados

Fonte: `backend/src/backend/models.py`; schema aplicado pelas migrações Alembic em `backend/migrations/`.

```mermaid
erDiagram
    edicao ||--o{ categoria : tem
    edicao ||--o{ votante : tem
    pessoa ||--o{ votante : "vota como"
    pessoa |o--o{ indicado : "indicada como"
    categoria ||--o{ indicado : tem
    categoria ||--o{ voto : recebe
    indicado ||--o{ voto : recebe
    categoria ||--o{ resultado : revela
    indicado ||--o{ resultado : vence
    categoria ||--o| desempate : "pode ter"
    desempate ||--o{ voto_desempate : recebe
    edicao |o--o| categoria : "revelando agora"

    edicao { int id PK  int ano UK  timestamptz encerrada_em  int revelando_id FK  string passo "categoria, indicados, empate ou vencedor" }
    pessoa { int id PK  string nome }
    categoria { int id PK  int edicao_id FK  string nome  bool texto_livre }
    indicado { int id PK  int categoria_id FK  int pessoa_id FK "nulo se não é pessoa"  string nome }
    votante { int id PK  int pessoa_id FK  int edicao_id FK  string token_hash UK }
    voto { int id PK  string token_hash "nulo após anonimizar"  int categoria_id FK  int indicado_id FK "nulo em texto livre"  string texto "nulo se há indicado" }
    resultado { int id PK  int categoria_id FK  int indicado_id FK "nulo em texto livre"  string texto "nulo se há indicado"  int votos "nulo se o host escolheu"  timestamptz revelado_em }
    desempate { int id PK  int categoria_id FK,UK  int_array empatados  timestamptz aberto_em  timestamptz fechado_em }
    voto_desempate { int id PK  int desempate_id FK  string token_hash "nulo após anonimizar"  int indicado_id FK }
```

## Regras garantidas pelo schema

| Regra | Como |
|-------|------|
| R15: tudo pertence a uma edição | `categoria.edicao_id`; indicado, voto, resultado e desempate chegam à edição pela categoria. `votante.edicao_id` direto. Nome de categoria é único por edição (`edicao_id, nome`). |
| R17: cadastro único da pessoa | `pessoa` não tem edição; cada `indicado`/`votante` aponta para a mesma `pessoa` em anos diferentes. Indicado que não é pessoa fica com `pessoa_id` nulo. |
| Um top 3 por link por categoria | `UNIQUE (voto.token_hash, voto.categoria_id, voto.posicao)` e `UNIQUE (voto.token_hash, voto.categoria_id, voto.indicado_id)`; `posicao` de 1 a 3 vale 3, 2 ou 1 ponto. |
| Voto não liga ao nome | `voto` guarda só o hash SHA-256 do token, sem FK para `votante`; nenhuma tabela guarda o token em texto puro. |
| R18: anonimizar mantém totais | `voto.token_hash` aceita nulo; NULLs não colidem na unicidade, e as linhas (totais) continuam. |
| Voto/resultado coerentes | FK composta `(indicado_id, categoria_id)` → `indicado (id, categoria_id)`: não dá para votar num indicado de outra categoria. |
| R3: empate divide o prêmio | `resultado` tem uma linha por vencedor (`UNIQUE categoria_id, indicado_id`). |
| R3: desempate só entre os empatados | `desempate.empatados` guarda os indicados empatados; `voto_desempate` é separado de `voto` (que já tem o voto original na categoria), um por link (`UNIQUE desempate_id, token_hash`). |
| R1: revelação passo a passo | `edicao.revelando_id` + `edicao.passo` (CHECK) guardam o passo atual; o telão reconecta e volta nele. Avançar trava a linha da edição (`FOR UPDATE`). |
| R13: Ballon D'or | Os concorrentes viram `indicado` da categoria Ballon D'or na apuração; `resultado.votos` guarda as categorias vencidas. |
| Categoria de texto livre | `categoria.texto_livre`: o amigo escreve a resposta em `voto.texto` (até 280 caracteres) e o host escolhe uma ou mais respostas vencedoras, gravadas em `resultado.texto` com `votos` nulo. Um `CHECK` exige exatamente um de `indicado_id` ou `texto` em `voto` e em `resultado`. Que o tipo do voto combine com a categoria é validado pela API. |
