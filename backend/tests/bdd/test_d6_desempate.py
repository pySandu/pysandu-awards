from mundo import feature, nomes
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from backend.models import Resultado

scenarios(feature("d6-desempate.feature"))


@given(
    parsers.parse(
        'a categoria "{cat}" fechada com {a:d} votos para "{x}", {b:d} para "{y}" e {c:d} para "{z}"'
    )
)
def _fechada(mundo, cat, a, x, b, y, c, z):
    mundo.categoria(cat, votos={x: a, y: b, z: c})


@when(parsers.parse('o co-host avança para o vencedor de "{cat}"'))
def _avanca_ate_vencedor(mundo, cat):
    mundo.revelar(cat)


@then(parsers.parse('o telão anuncia empate entre "{a}" e "{b}"'))
def _anuncia_empate(mundo, a, b):
    t = mundo.telao()
    assert t["passo"] == "empate" and t["empatados"] == [a, b] and not t["vencedores"]


@then(
    parsers.parse(
        'a Voting UI de cada amigo mostra o desempate de "{cat}" só com "{a}" e "{b}"'
    )
)
def _amigos_veem(mundo, cat, a, b):
    # Amigos fora do empate; quem está empatado é coberto no cenário próprio.
    for amigo in ("Ana", "Dani"):
        mundo.votante(amigo)
        d = mundo.cedula(amigo).json()["desempate"]
        assert d["categoria"] == cat
        assert [i["nome"] for i in d["indicados"]] == [a, b]


def _empate(mundo):
    mundo.revelar("Melhor meme")
    assert mundo.telao()["passo"] == "empate"


@given(
    parsers.parse(
        'que o desempate de "{cat}" recebeu {a:d} votos para "{x}" e {b:d} para "{y}"'
    )
)
def _desempate_votado(mundo, cat, a, x, b, y):
    _empate(mundo)
    mundo.desempatar({x: a, y: b})


@when("o co-host fecha o desempate")
def _fecha(mundo):
    assert mundo.avancar().status_code == 200


@then(parsers.parse('o telão mostra "{nome}" como vencedor de "{cat}"'))
def _vencedor(mundo, nome, cat):
    t = mundo.telao()
    assert t["passo"] == "vencedor" and t["categoria"] == cat
    assert [v["nome"] for v in t["vencedores"]] == [nome]


@then(parsers.parse('o telão mostra {lista} como vencedores de "{cat}"'))
def _vencedores(mundo, lista, cat):
    t = mundo.telao()
    assert t["passo"] == "vencedor" and t["categoria"] == cat
    assert [v["nome"] for v in t["vencedores"]] == nomes(lista)


@then(parsers.parse('o resultado gravado de "{cat}" tem os dois vencedores'))
def _gravado(mundo, db, cat):
    ids = mundo.cat(cat)["indicados"]
    gravados = db.scalars(
        select(Resultado.indicado_id).where(
            Resultado.categoria_id == mundo.cat(cat)["id"]
        )
    ).all()
    assert sorted(gravados) == sorted([ids["Bruno"], ids["Caio"]])
    [r] = mundo.api.get("/resultados").json()
    assert [v["nome"] for v in r["vencedores"]] == ["Bruno", "Caio"]


@given(parsers.parse('que o desempate de "{cat}" está aberto'))
def _aberto(mundo, cat):
    _empate(mundo)


@when(parsers.parse('"{nome}" abre o desempate'))
def _abre_desempate(mundo, ctx, nome):
    mundo.votante(nome)
    ctx["nome"] = nome
    ctx["desempate"] = mundo.cedula(nome).json()["desempate"]


@then(parsers.parse('só "{nome}" aparece como opção'))
def _so_opcao(mundo, ctx, nome):
    assert [i["nome"] for i in ctx["desempate"]["indicados"]] == [nome]
    # Autovoto direto na API também é recusado.
    proprio = mundo.cat("Melhor meme")["indicados"][ctx["nome"]]
    r = mundo.api.put(
        "/cedula/desempate",
        json={"indicado_id": proprio},
        headers=mundo.headers(ctx["nome"]),
    )
    assert r.status_code == 422
