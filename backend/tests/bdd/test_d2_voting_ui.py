from mundo import feature, nomes
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from backend.models import Voto
from backend.votacao import hash_token

scenarios(feature("d2-voting-ui.feature"))


# --- Contexto ----------------------------------------------------------------


@given(parsers.parse('que "{nome}" tem um link pessoal válido'))
def _link_valido(mundo, nome):
    mundo.votante(nome)


@given(parsers.parse('a categoria "{cat}" está aberta com os indicados "{a}" e "{b}"'))
@given(parsers.parse('a categoria "{cat}" aberta com os indicados "{a}" e "{b}"'))
def _categoria_aberta(mundo, cat, a, b):
    mundo.categoria(cat, indicados=[a, b], estado="aberta")


# --- R11 ---------------------------------------------------------------------


@when(parsers.parse('"{nome}" abre seu link no celular'))
@when(parsers.parse('"{nome}" abre seu link de novo'))
def _abre_link(mundo, ctx, nome):
    # Só o token do amigo: a sessão de admin do cliente é substituída.
    ctx["resp"] = mundo.cedula(nome)
    assert ctx["resp"].status_code == 200


@then("ela vê as categorias abertas")
def _ve_abertas(ctx):
    assert [c["nome"] for c in ctx["resp"].json()["categorias"]] == ["Melhor meme"]


@then("não precisa criar conta nem informar senha")
def _sem_conta(mundo, ctx):
    # O link basta: nenhum cadastro ou login foi feito para o amigo abrir a cédula.
    assert (
        ctx["resp"].request.headers["Authorization"]
        == mundo.headers("Ana")["Authorization"]
    )


@when(parsers.parse('"{nome}" vota em "{alvo}" na categoria "{cat}"'))
@given(parsers.parse('que "{nome}" votou em "{alvo}" na categoria "{cat}"'))
def _vota(mundo, ctx, nome, alvo, cat):
    ctx["antes"] = mundo.total_votos()
    ctx["resp"] = mundo.votar(nome, cat, alvo)
    assert ctx["resp"].status_code == 200


@then(parsers.parse('o voto de "{nome}" em "{cat}" já está registrado'))
def _registrado(mundo, db, nome, cat):
    c = mundo.cat(cat)
    voto = db.scalar(
        select(Voto).where(
            Voto.categoria_id == c["id"],
            Voto.token_hash == hash_token(mundo.tokens[nome]),
            Voto.posicao == 1,
        )
    )
    assert voto is not None and voto.indicado_id == c["indicados"]["Bruno"]


@given(
    parsers.parse(
        'que "{nome}" votou em {k:d} das {total:d} categorias e fechou o navegador'
    )
)
def _votou_em_parte(mundo, ctx, nome, k, total):
    for i in range(total - 1):
        mundo.categoria(f"Cat {i}", indicados=["Bruno", "Caio"], estado="aberta")
    nomes_cats = ["Melhor meme", *(f"Cat {i}" for i in range(total - 1))]
    for cat in nomes_cats[:k]:
        assert mundo.votar(nome, cat, "Bruno").status_code == 200
    ctx["votadas"] = set(nomes_cats[:k])


@then(parsers.parse("ela vê as {k:d} categorias já votadas marcadas"))
def _votadas(ctx, k):
    marcadas = {c["nome"] for c in ctx["resp"].json()["categorias"] if c["voto"]}
    assert len(marcadas) == k and marcadas == ctx["votadas"]


@then(parsers.parse("pode votar nas {k:d} restantes"))
def _restantes(mundo, ctx, k):
    faltam = [c for c in ctx["resp"].json()["categorias"] if not c["voto"]]
    assert len(faltam) == k
    for c in faltam:
        r = mundo.api.put(
            f"/cedula/votos/{c['id']}",
            json={"indicados": [i["id"] for i in c["indicados"]][:3]},
            headers=mundo.headers("Ana"),
        )
        assert r.status_code == 200


# --- R4 ----------------------------------------------------------------------


@then(parsers.parse('"{nome}" tem exatamente {n:d} voto em "{cat}", para "{alvo}"'))
def _um_voto(mundo, db, nome, n, cat, alvo):
    c = mundo.cat(cat)
    votos = db.scalars(
        select(Voto).where(
            Voto.categoria_id == c["id"],
            Voto.token_hash == hash_token(mundo.tokens[nome]),
            Voto.posicao == 1,
        )
    ).all()
    assert len(votos) == n and votos[0].indicado_id == c["indicados"][alvo]


@given("um token que não existe")
def _token_inexistente(ctx):
    ctx["headers"] = {"Authorization": "Bearer token-que-nao-existe"}


@given(parsers.parse('o link antigo de "{nome}", já reemitido'))
def _link_antigo(mundo, ctx, nome):
    ctx["headers"] = mundo.headers(nome)
    votante = next(v for v in mundo.detalhe()["votantes"] if v["nome"] == nome)
    assert (
        mundo.api.post(f"/admin/votantes/{votante['id']}/reemitir").status_code == 200
    )


@given(parsers.parse('que a categoria "{cat}" está fechada'))
def _fechada(mundo, ctx, cat):
    mundo.estado(cat, "fechada")
    ctx["headers"] = mundo.headers("Ana")


@when(parsers.parse('é enviado um voto para "{alvo}" na categoria "{cat}"'))
def _voto_enviado(mundo, ctx, alvo, cat):
    ctx["antes"] = mundo.total_votos()
    ctx["resp"] = mundo.votar("Ana", cat, alvo, headers=ctx["headers"])


@then("o voto é recusado")
def _recusado(ctx):
    assert ctx["resp"].status_code in (401, 409, 422)


@then("nenhuma contagem é alterada")
def _contagem(mundo, ctx):
    assert mundo.total_votos() == ctx["antes"]


# --- R5 ----------------------------------------------------------------------


@when(parsers.parse('"{nome}" abre a categoria "{cat}"'))
def _abre_categoria(mundo, ctx, nome, cat):
    ctx["opcoes"] = mundo.opcoes(nome, cat)


@then(parsers.parse("só {lista} aparece como opção"))
@then(parsers.parse("só {lista} aparecem como opção"))
def _so_opcoes(ctx, lista):
    assert ctx["opcoes"] == nomes(lista)


@given(
    parsers.parse('a categoria "{cat}" aberta a todo o grupo, com os votantes {lista}')
)
def _grupo(mundo, cat, lista):
    for n in nomes(lista):
        mundo.votante(n)
    mundo.categoria(cat, grupo=True, estado="aberta")


@when(parsers.parse('é enviado um voto do token de "{nome}" para "{alvo}"'))
def _autovoto(mundo, ctx, nome, alvo):
    ctx["antes"] = mundo.total_votos()
    ctx["resp"] = mundo.votar(nome, "Mais atrasado", alvo)
