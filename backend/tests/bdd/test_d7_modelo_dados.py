from mundo import feature
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import func, select

from backend.models import (
    Categoria,
    Edicao,
    Indicado,
    Pessoa,
    Resultado,
    Voto,
)

scenarios(feature("d7-modelo-dados.feature"))


def _normais(mundo, ano):
    return [c for c in mundo.detalhe(ano)["categorias"] if not c["ballon_dor"]]


@given(parsers.parse('as edições "{a:d}" e "{b:d}" cadastradas'))
def _edicoes(mundo, a, b):
    mundo.edicao(a)
    mundo.edicao(b)


# --- R15 ---------------------------------------------------------------------


@given(parsers.parse('a categoria "{cat}" na edição "{a:d}" e na edição "{b:d}"'))
def _mesma_categoria(mundo, cat, a, b):
    mundo.categoria(cat, votos={"Bruno": 3, "Caio": 1}, ano=a)
    mundo.categoria(cat, votos={"Ana": 2, "Dani": 5}, ano=b)


@when(parsers.parse('são listadas as categorias da edição "{ano:d}"'))
def _lista(mundo, ctx, ano):
    ctx["categorias"] = _normais(mundo, ano)


@then(
    parsers.parse(
        'aparece só a "{cat}" de "{ano:d}", com seus próprios indicados e votos'
    )
)
def _so_a_dessa(mundo, db, ctx, cat, ano):
    [c] = ctx["categorias"]
    assert c["id"] == mundo.cat(cat, ano)["id"] != mundo.cat(cat, 2026)["id"]
    assert sorted(i["nome"] for i in c["indicados"]) == ["Ana", "Dani"]
    ids = mundo.cat(cat, ano)["indicados"]
    contagem = dict(
        db.execute(
            select(Voto.indicado_id, func.count())
            .where(Voto.categoria_id == c["id"])
            .group_by(Voto.indicado_id)
        ).all()
    )
    assert contagem == {ids["Ana"]: 2, ids["Dani"]: 5}


# --- R17 ---------------------------------------------------------------------


@given(parsers.parse('que "{nome}" foi indicada em "{a:d}" e em "{b:d}"'))
def _indicada_em_dois(mundo, nome, a, b):
    mundo.categoria("Melhor meme", indicados=[nome, "Bruno"], ano=a)
    mundo.categoria("Melhor meme", indicados=[nome, "Bruno"], ano=b)


@when(parsers.parse('o host cadastra os indicados de "{ano:d}"'))
def _cadastra_indicados(mundo, ctx, ano):
    # Escolhe do cadastro (GET /admin/pessoas) em vez de criar outra Ana.
    cadastro = {p["nome"]: p["id"] for p in mundo.api.get("/admin/pessoas").json()}
    ctx["ana"] = cadastro["Ana"]
    r = mundo.api.post(
        f"/admin/edicoes/{mundo.edicao(ano)}/categorias",
        json={"nome": "Mais atrasado", "indicados": [{"pessoa_id": cadastro["Ana"]}]},
    )
    assert r.status_code == 201
    ctx["indicado"] = r.json()["indicados"][0]


@then(
    parsers.parse('"{nome}" é escolhida do cadastro existente, sem criar outra pessoa')
)
def _sem_duplicar(db, ctx, nome):
    assert ctx["indicado"]["pessoa_id"] == ctx["ana"]
    assert (
        db.scalar(select(func.count()).select_from(Pessoa).where(Pessoa.nome == nome))
        == 1
    )


@then(
    parsers.parse('as vitórias de "{nome}" nas duas edições aparecem no mesmo cadastro')
)
def _vitorias(mundo, db, ctx, nome):
    for ano in (2026, 2027):
        c = mundo.cat("Melhor meme", ano)
        db.add(
            Resultado(categoria_id=c["id"], indicado_id=c["indicados"][nome], votos=1)
        )
    db.flush()
    anos = db.scalars(
        select(Edicao.ano)
        .join(Categoria, Categoria.edicao_id == Edicao.id)
        .join(Resultado, Resultado.categoria_id == Categoria.id)
        .join(Indicado, Indicado.id == Resultado.indicado_id)
        .where(Indicado.pessoa_id == ctx["ana"])
        .order_by(Edicao.ano)
    ).all()
    assert anos == [2026, 2027]
    for ano in (2026, 2027):
        [r] = mundo.api.get("/resultados", params={"ano": ano}).json()
        assert [v["nome"] for v in r["vencedores"]] == [nome]


# --- R18 ---------------------------------------------------------------------


def _contagens(db):
    return {
        m.__name__: db.scalar(select(func.count()).select_from(m))
        for m in (Categoria, Indicado, Resultado, Voto)
    }


@when(parsers.parse('o host encerra a edição "{ano:d}"'))
def _encerra(mundo, db, ctx, ano):
    mundo.categoria("Melhor meme", votos={"Bruno": 3, "Caio": 1}, ano=ano)
    c = mundo.cat("Melhor meme", ano)
    db.add(
        Resultado(categoria_id=c["id"], indicado_id=c["indicados"]["Bruno"], votos=3)
    )
    db.flush()
    ctx["antes"] = _contagens(db)
    r = mundo.api.post(f"/admin/edicoes/{mundo.edicao(ano)}/encerrar")
    assert r.status_code == 200 and r.json()["encerrada"]


@then(
    parsers.parse(
        'categorias, indicados, resultados e votos de "{ano:d}" continuam no banco'
    )
)
def _continuam(db, ctx, ano):
    assert ctx["antes"]["Voto"] == 4 and ctx["antes"]["Resultado"] == 1
    assert _contagens(db) == ctx["antes"]


@given(
    parsers.parse(
        'que "{cat}" de "{ano:d}" teve {a:d} votos para "{x}" e {b:d} para "{y}"'
    )
)
def _votos_da_edicao(mundo, ctx, cat, ano, a, x, b, y):
    mundo.categoria(cat, votos={x: a, y: b}, ano=ano)


@when(parsers.parse('os votos da edição "{ano:d}" são anonimizados'))
def _anonimiza(mundo, ano):
    eid = mundo.edicao(ano)
    assert mundo.api.post(f"/admin/edicoes/{eid}/encerrar").status_code == 200
    assert mundo.api.post(f"/admin/edicoes/{eid}/anonimizar").status_code == 200


@then(parsers.parse('nenhum voto de "{ano:d}" continua ligado a um hash de token'))
def _sem_hash(db, ano):
    ligados = db.scalar(
        select(func.count())
        .select_from(Voto)
        .join(Categoria, Categoria.id == Voto.categoria_id)
        .join(Edicao, Edicao.id == Categoria.edicao_id)
        .where(Edicao.ano == ano, Voto.token_hash.is_not(None))
    )
    assert ligados == 0


@then(
    parsers.parse(
        '"{cat}" de "{ano:d}" continua com {a:d} votos para "{x}" e {b:d} para "{y}"'
    )
)
def _totais(mundo, db, cat, ano, a, x, b, y):
    c = mundo.cat(cat, ano)
    contagem = dict(
        db.execute(
            select(Voto.indicado_id, func.count())
            .where(Voto.categoria_id == c["id"])
            .group_by(Voto.indicado_id)
        ).all()
    )
    assert contagem == {c["indicados"][x]: a, c["indicados"][y]: b}
