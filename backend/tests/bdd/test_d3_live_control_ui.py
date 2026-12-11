from mundo import feature
from pytest_bdd import given, parsers, scenarios, then, when

scenarios(feature("d3-live-control-ui.feature"))


@given("que o co-host entrou na Live Control UI com a senha de admin")
def _cohost(mundo):
    assert mundo.api.get("/admin/sessao").status_code == 200
    assert mundo.controle()["edicao_id"] == mundo.eid


@given("o telão está exibindo a Live UI")
def _telao(mundo):
    assert mundo.api.get("/ao-vivo").status_code == 200


# --- R1 ----------------------------------------------------------------------


@given(parsers.parse('a categoria "{cat}" fechada, com votos e ainda não revelada'))
def _fechada_com_votos(mundo, cat):
    mundo.categoria(cat, votos={"Bruno": 3, "Caio": 1})


@when("o co-host avança a revelação")
def _avanca(mundo):
    assert mundo.avancar().status_code == 200


@then(parsers.parse('o telão mostra a categoria "{cat}"'))
def _mostra_categoria(mundo, cat):
    t = mundo.telao()
    assert (t["passo"], t["categoria"], t["indicados"]) == ("categoria", cat, [])


@then(parsers.parse('o telão mostra os indicados de "{cat}"'))
def _mostra_indicados(mundo, cat):
    t = mundo.telao()
    assert t["passo"] == "indicados" and t["categoria"] == cat
    assert t["indicados"] == ["Bruno", "Caio"] and t["vencedores"] == []


@then(parsers.parse('o telão mostra o vencedor de "{cat}"'))
def _mostra_vencedor(mundo, cat):
    t = mundo.telao()
    assert t["passo"] == "vencedor" and t["categoria"] == cat
    assert [v["nome"] for v in t["vencedores"]] == ["Bruno"]


@given(parsers.parse('a categoria "{cat}" aberta'))
def _aberta(mundo, cat):
    mundo.categoria(cat, votos={"Bruno": 1}, estado="aberta")


@when(parsers.parse('o co-host inicia a revelação de "{cat}"'))
def _inicia(mundo, ctx, cat):
    ctx["antes"] = mundo.telao()["categoria"]
    assert mundo.iniciar(cat).status_code == 200


@then(
    parsers.parse('a votação de "{cat}" é fechada antes de o telão mostrar a categoria')
)
def _fechada_antes(mundo, ctx, cat):
    assert ctx["antes"] is None
    [c] = [c for c in mundo.detalhe()["categorias"] if c["nome"] == cat]
    assert c["estado"] == "fechada"
    assert mundo.telao()["categoria"] == cat


# --- R14 ---------------------------------------------------------------------


def _reveladas(mundo, reveladas, total):
    for i in range(total):
        mundo.categoria(f"Cat {i}", votos={"Bruno": 2, "Caio": 1})
    for i in range(reveladas):
        mundo.revelar(f"Cat {i}")


@given(parsers.parse("que {n:d} das {total:d} categorias foram reveladas"))
def _parte_revelada(mundo, ctx, n, total):
    _reveladas(mundo, n, total)
    ctx["faltam"] = [f"Cat {i}" for i in range(n, total)]


@given(parsers.parse("que as {total:d} categorias foram reveladas"))
def _todas_reveladas(mundo, total):
    _reveladas(mundo, total, total)


@when("o co-host tenta revelar o Ballon D'or")
def _tenta_ballon(mundo, ctx):
    c = mundo.controle()
    ctx["controle"] = c
    ctx["resp"] = mundo.api.post(
        f"/admin/edicoes/{mundo.eid}/revelacao/iniciar",
        json={"categoria_id": c["ballon_id"]},
    )


@then("o comando é recusado")
def _recusado(mundo, ctx):
    assert ctx["resp"].status_code == 409
    assert not mundo.telao()["ballon_dor"]


@then("a Live Control UI indica a categoria que falta")
def _indica_falta(ctx):
    assert not ctx["controle"]["ballon_liberado"]
    assert [p["nome"] for p in ctx["controle"]["pendentes"]] == ctx["faltam"]
    assert ctx["faltam"][0] in ctx["resp"].json()["detail"]


@then("o telão mostra o Ballon D'or")
def _mostra_ballon(mundo):
    t = mundo.telao()
    assert t["ballon_dor"] and t["categoria"] == "Ballon D'or"
