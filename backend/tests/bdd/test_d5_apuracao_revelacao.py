import json

from mundo import feature
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from backend.models import Categoria, Edicao, Indicado, Resultado, Voto
from backend.votacao import hash_token

scenarios(feature("d5-apuracao-revelacao.feature"))

# Indicados que não são pessoa: não concorrem ao Ballon D'or (R13).
AVULSOS = {"Churrasco de março"}


@given(parsers.parse('a edição "{ano:d}"'))
def _edicao(mundo, ano):
    mundo.edicao(ano)


@given(
    parsers.parse(
        'a categoria "{cat}" fechada com {a:d} votos para "{x}" e {b:d} para "{y}"'
    )
)
def _fechada(mundo, cat, a, x, b, y):
    mundo.categoria(cat, votos={x: a, y: b})


# --- R2 ----------------------------------------------------------------------


@given(parsers.parse('que "{cat}" ainda não foi revelada'))
def _nao_revelada(mundo, cat):
    assert mundo.api.get("/resultados").json() == []


@when(parsers.parse("{quem} acessa {onde}"))
def _acessa(mundo, ctx, quem, onde):
    api = mundo.api
    ctx["publico"] = onde != "a Admin UI"
    if onde == "a Admin UI":
        r = api.get(f"/admin/edicoes/{mundo.eid}")
    elif onde == "a Live Control UI":
        r = api.get(f"/admin/edicoes/{mundo.eid}/revelacao")
    elif onde == "a Voting UI":
        mundo.votante("Ana")
        r = mundo.cedula("Ana")
    else:
        assert onde == "a API de resultados"
        r = api.get("/resultados")
        ctx["telao"] = api.get("/ao-vivo")
    assert r.status_code == 200
    ctx["resp"] = r


def _vencedores(obj) -> list:
    """Todo valor não vazio sob uma chave de vencedor, em qualquer nível."""
    if isinstance(obj, dict):
        achados = [v for k, v in obj.items() if "vencedor" in k and v]
        return achados + [w for v in obj.values() for w in _vencedores(v)]
    if isinstance(obj, list):
        return [w for v in obj for w in _vencedores(v)]
    return []


@then(parsers.parse('não vê contagem de votos nem vencedor de "{cat}"'))
def _sem_parciais(ctx, cat):
    for r in (ctx["resp"], ctx.get("telao")):
        if r is None:
            continue
        corpo = r.json()
        assert '"votos"' not in r.text and not _vencedores(corpo)
        if ctx["publico"]:
            # Fora da Admin UI nem o nome dos candidatos antecipa o resultado.
            assert "Bruno" not in r.text and "Caio" not in r.text
        else:
            assert not any(isinstance(v, int) and v in (3, 1) for v in _numeros(corpo))


def _numeros(obj):
    """Valores numéricos sob chaves que sugerem contagem."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "voto" in k or "contagem" in k:
                yield v
            yield from _numeros(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _numeros(v)


@when(parsers.parse('o co-host revela o vencedor de "{cat}"'))
def _revela(mundo, cat):
    mundo.revelar(cat)


@then(parsers.parse('a API de resultados informa "{nome}" como vencedor de "{cat}"'))
def _resultado(mundo, nome, cat):
    [r] = [r for r in mundo.api.get("/resultados").json() if r["categoria"] == cat]
    assert [v["nome"] for v in r["vencedores"]] == [nome]


# --- R6 ----------------------------------------------------------------------


def _voto_da_ana(mundo, ctx, alvo, cat):
    """A categoria do contexto está fechada: reabre só para este voto."""
    mundo.votante("Ana")
    mundo.estado(cat, "aberta")
    r = mundo.votar("Ana", cat, alvo)
    assert r.status_code == 200
    mundo.estado(cat, "fechada")


@when(parsers.parse('"{nome}" vota em "{alvo}" na categoria "{cat}"'))
def _vota(mundo, ctx, nome, alvo, cat):
    _voto_da_ana(mundo, ctx, alvo, cat)


@then("o registro do voto contém o hash do token e o indicado")
def _registro(mundo, db):
    voto = db.scalar(
        select(Voto).where(
            Voto.token_hash == hash_token(mundo.tokens["Ana"]), Voto.posicao == 1
        )
    )
    assert voto.indicado_id == mundo.cat("Melhor meme")["indicados"]["Bruno"]


@then(parsers.parse('não contém o nome nem o token de "{nome}"'))
def _sem_identidade(mundo, db, nome):
    voto = db.scalar(
        select(Voto).where(Voto.token_hash == hash_token(mundo.tokens[nome]))
    )
    colunas = [c.name for c in Voto.__table__.columns]
    assert colunas == [
        "id",
        "token_hash",
        "categoria_id",
        "indicado_id",
        "texto",
        "posicao",
    ]
    valores = " ".join(str(getattr(voto, c)) for c in colunas)
    assert nome not in valores and mundo.tokens[nome] not in valores


@when("o host navega por toda a Admin UI")
def _navega(mundo, ctx):
    # Browser não cabe aqui: a Admin UI só mostra o que estas rotas devolvem.
    _voto_da_ana(mundo, ctx, "Bruno", "Melhor meme")
    eid = mundo.eid
    rotas = [
        "/admin/sessao",
        "/admin/edicoes",
        f"/admin/edicoes/{eid}",
        "/admin/pessoas",
        f"/admin/edicoes/{eid}/revelacao",
    ]
    ctx["telas"] = {r: mundo.api.get(r) for r in rotas}


@then("nenhuma tela mostra em quem um amigo votou")
def _sem_votos_individuais(mundo, ctx):
    for rota, r in ctx["telas"].items():
        assert r.status_code == 200, rota
        assert "token" not in r.text and '"votos"' not in r.text, rota
        assert mundo.tokens["Ana"] not in r.text
        assert hash_token(mundo.tokens["Ana"]) not in r.text
        assert "voto" not in json.dumps([k for k in _chaves(r.json())]).replace(
            "votos_desempate", ""
        ), rota


def _chaves(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _chaves(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _chaves(v)


# --- R13 ---------------------------------------------------------------------


def _vence(mundo, nome, k):
    """Revela k categorias vencidas por `nome`; Bruno ganha primeiro a do contexto."""
    n = len([1 for (_, c) in mundo.cats if c.startswith("Vitória")])
    meme = mundo.cats.get((2026, "Melhor meme"), {})
    if nome == "Bruno" and meme and "revelada" not in meme:
        mundo.revelar("Melhor meme")
        meme["revelada"] = True
        k -= 1
    for i in range(k):
        cat = f"Vitória {n + i}"
        if nome in AVULSOS:
            mundo.categoria(cat, avulsos=[nome], votos={nome: 1})
        else:
            mundo.categoria(cat, votos={nome: 2, "Zé": 1})
        mundo.revelar(cat)


@given(parsers.parse('que "{a}" venceu {n:d} categorias e "{b}" venceu {m:d}'))
def _duas_vitorias(mundo, a, n, b, m):
    _vence(mundo, a, n)
    _vence(mundo, b, m)


@given(
    parsers.parse(
        'que "{a}" venceu {n:d} categorias sozinho e dividiu "{cat}" com "{b}"'
    )
)
def _dividiu(mundo, a, n, cat, b):
    # Empate de 3 a 3 em "Melhor meme" e desempate empatado: os dois dividem.
    mundo.votos(mundo.cat(cat)["id"], 2, indicado_id=mundo.cat(cat)["indicados"][b])
    mundo.revelar(cat)
    assert mundo.telao()["passo"] == "empate"
    mundo.desempatar({a: 1, b: 1})
    assert mundo.avancar().status_code == 200
    mundo.cats[(2026, cat)]["revelada"] = True
    _vence(mundo, a, n)


@given(parsers.parse('"{nome}" venceu {n:d} categorias'))
def _vitorias(mundo, nome, n):
    _vence(mundo, nome, n)


@given(parsers.parse('que "{a}" e "{b}" venceram {n:d} categorias cada'))
def _empate_de_vitorias(mundo, a, b, n):
    _vence(mundo, a, n)
    _vence(mundo, b, n)


@when("o Ballon D'or é apurado")
def _apura(mundo, ctx):
    ctx["tela"] = mundo.revelar_ballon()


@then(parsers.parse('o vencedor do Ballon D\'or é "{nome}"'))
def _vencedor_ballon(ctx, nome):
    assert [v["nome"] for v in ctx["tela"]["vencedores"]] == [nome]


@then(parsers.parse('o vencedor do Ballon D\'or é "{nome}" com {n:d} categorias'))
def _vencedor_ballon_n(ctx, nome, n):
    assert ctx["tela"]["vencedores"] == [{"nome": nome, "vitorias": n}]


@then(parsers.parse('é aberta uma votação de desempate só entre "{a}" e "{b}"'))
def _desempate_ballon(ctx, a, b):
    assert ctx["tela"]["passo"] == "empate"
    assert sorted(ctx["tela"]["empatados"]) == sorted([a, b])


# --- R16 ---------------------------------------------------------------------


@then(
    parsers.parse(
        'o resultado "{nome}" fica gravado na edição "{ano:d}" com data e hora da revelação'
    )
)
def _gravado(db, nome, ano):
    [r] = db.scalars(
        select(Resultado)
        .join(Categoria, Categoria.id == Resultado.categoria_id)
        .join(Edicao, Edicao.id == Categoria.edicao_id)
        .where(Edicao.ano == ano)
    ).all()
    assert r.revelado_em is not None
    assert db.get(Indicado, r.indicado_id).nome == nome


@given(parsers.parse('que "{nome}" foi revelado vencedor de "{cat}"'))
def _revelado(mundo, nome, cat):
    mundo.revelar(cat)
    assert mundo.telao()["vencedores"][0]["nome"] == nome


@when(parsers.parse('os votos de "{cat}" são anonimizados'))
def _anonimiza(mundo, cat):
    # Anonimizar exige a edição encerrada (R18).
    assert mundo.api.post(f"/admin/edicoes/{mundo.eid}/encerrar").status_code == 200
    assert mundo.api.post(f"/admin/edicoes/{mundo.eid}/anonimizar").status_code == 200


@then(parsers.parse('o vencedor gravado de "{cat}" continua sendo "{nome}"'))
def _continua(mundo, db, cat, nome):
    [r] = mundo.api.get("/resultados", params={"ano": 2026}).json()
    assert r["categoria"] == cat and [v["nome"] for v in r["vencedores"]] == [nome]
    votos = db.scalars(
        select(Voto).where(Voto.categoria_id == mundo.cat(cat)["id"])
    ).all()
    assert len(votos) == 4 and all(v.token_hash is None for v in votos)
