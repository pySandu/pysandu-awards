# Ensaio de carga (#20)

Cenário `d9-deploy.feature` › **Ensaio de carga antes da cerimônia**.

## Como rodar

```sh
cd backend
ADMIN_PASSWORD=... uv run python scripts/ensaio_carga.py \
  --api https://pysandu-awards-api.onrender.com --site https://pysanduawards.vercel.app
```

O script cria uma edição descartável (ano 2000) com 30 votantes "Ensaio NN" e 3 categorias do grupo, e simula a noite durante 90 s:
- 30 amigos abrem a cédula, votam nas 3 categorias e deixam a página aberta, que confere o desempate a cada 5 s.
- 2 telões seguem `/ao-vivo/eventos`.
- O Live Control atualiza a cada 2 s.

No fim, a edição é encerrada. A limpeza (apagar a edição 2000 e as pessoas "Ensaio NN") é feita depois no banco, com os ids que o script imprime.

## Resultado: 11/12/2026, produção (Render free + Neon free)

| Medida | Valor |
|--------|-------|
| Requisições | 516, mais as conexões SSE dos 2 telões |
| Falhas | **0** |
| Latência mediana | 1861 ms |
| Latência p95 | 2834 ms |
| Latência máxima | 4659 ms |

**Atendeu ao cenário:** todas as requisições foram respondidas sem erro.

**Atenção:** a latência é alta.

- **Causa provável:** o banco está em São Paulo (Neon `aws-sa-east-1`) e a API está no Oregon (região padrão do Render). Cada consulta atravessa o continente, e cada requisição faz várias.
- **Efeito na cerimônia:** cada voto e cada toque do co-host leva cerca de 2 s.
- **Para reduzir:** pôr os dois na mesma região. O Render não tem São Paulo, então o caminho é criar o projeto Neon em `aws-us-east-1` (ou `us-east-2`) e o serviço do Render em Virginia (ou Ohio).
