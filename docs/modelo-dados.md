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

    edicao { int id PK  int ano UK  timestamptz encerrada_em }
    pessoa { int id PK  string nome }
    categoria { int id PK  int edicao_id FK  string nome  bool texto_livre }
    indicado { int id PK  int categoria_id FK  int pessoa_id FK "nulo se não é pessoa"  string nome }
    votante { int id PK  int pessoa_id FK  int edicao_id FK  string token_hash UK }
    voto { int id PK  string token_hash "nulo após anonimizar"  int categoria_id FK  int indicado_id FK "nulo em texto livre"  string texto "nulo se há indicado" }
    resultado { int id PK  int categoria_id FK  int indicado_id FK "nulo em texto livre"  string texto "nulo se há indicado"  int votos "nulo se o host escolheu"  timestamptz revelado_em }
    desempate { int id PK  int categoria_id FK,UK  timestamptz aberto_em  timestamptz fechado_em }
```

## Regras garantidas pelo schema

| Regra | Como |
|-------|------|
| R15: tudo pertence a uma edição | `categoria.edicao_id`; indicado, voto, resultado e desempate chegam à edição pela categoria. `votante.edicao_id` direto. Nome de categoria é único por edição (`edicao_id, nome`). |
| R17: cadastro único da pessoa | `pessoa` não tem edição; cada `indicado`/`votante` aponta para a mesma `pessoa` em anos diferentes. Indicado que não é pessoa fica com `pessoa_id` nulo. |
| Um voto por link por categoria | `UNIQUE (voto.token_hash, voto.categoria_id)`. |
| Voto não liga ao nome | `voto` guarda só o hash SHA-256 do token, sem FK para `votante`; nenhuma tabela guarda o token em texto puro. |
| R18: anonimizar mantém totais | `voto.token_hash` aceita nulo; NULLs não colidem na unicidade, e as linhas (totais) continuam. |
| Voto/resultado coerentes | FK composta `(indicado_id, categoria_id)` → `indicado (id, categoria_id)`: não dá para votar num indicado de outra categoria. |
| R3: empate divide o prêmio | `resultado` tem uma linha por vencedor (`UNIQUE categoria_id, indicado_id`). |
| Categoria de texto livre | `categoria.texto_livre`: o amigo escreve a resposta em `voto.texto` (até 280 caracteres) e o host escolhe uma ou mais respostas vencedoras, gravadas em `resultado.texto` com `votos` nulo. Um `CHECK` exige exatamente um de `indicado_id` ou `texto` em `voto` e em `resultado`. Que o tipo do voto combine com a categoria é validado pela API. |
