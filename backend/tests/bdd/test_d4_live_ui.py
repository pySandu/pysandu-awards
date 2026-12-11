"""Navegador em tela cheia e reconexão do EventSource não são verificáveis sem
browser; o telão só lê GET /ao-vivo (e o primeiro evento do SSE é o mesmo
snapshot), então cada cenário é checado pelo estado que essa API serve."""

from mundo import feature
from pytest_bdd import given, parsers, scenarios, then, when

scenarios(feature("d4-live-ui.feature"))


def _meme(mundo):
    if (2026, "Melhor meme") not in mundo.cats:
        mundo.categoria("Melhor meme", votos={"Bruno": 3, "Caio": 1})


@given("que o telão está exibindo a Live UI em tela cheia")
def _telao(mundo):
    assert mundo.api.get("/ao-vivo").status_code == 200


# --- R1 ----------------------------------------------------------------------


@when(parsers.parse('o co-host avança para os indicados de "{cat}"'))
def _avanca_ate_indicados(mundo, ctx, cat):
    _meme(mundo)
    ctx["antes"] = mundo.telao()
    assert mundo.iniciar(cat).status_code == 200
    assert mundo.avancar().status_code == 200


@then(
    parsers.parse('o telão passa a mostrar os indicados de "{cat}" sem ser recarregado')
)
def _atualizou(mundo, ctx, cat):
    # Sem ação no telão: a mesma leitura pública que ele repete já traz o novo passo.
    assert ctx["antes"]["passo"] is None
    t = mundo.telao()
    assert (t["passo"], t["categoria"], t["indicados"]) == (
        "indicados",
        cat,
        ["Bruno", "Caio"],
    )


@given(parsers.parse('que o telão perdeu a conexão durante a revelação de "{cat}"'))
def _perdeu_conexao(mundo, ctx, cat):
    _meme(mundo)
    mundo.iniciar(cat)
    mundo.avancar()
    # Enquanto o telão está fora, a revelação segue.
    ctx["esperado"] = mundo.controle()["tela"]


@when("a conexão volta")
def _volta(mundo, ctx):
    ctx["tela"] = mundo.telao()


@then("o telão mostra o passo atual da revelação")
def _passo_atual(ctx):
    assert ctx["tela"] == ctx["esperado"]
    assert ctx["tela"]["passo"] == "indicados"


# --- R14 ---------------------------------------------------------------------


@given("que o Ballon D'or foi revelado")
def _ballon_revelado(mundo, ctx):
    _meme(mundo)
    mundo.revelar("Melhor meme")
    ctx["tela"] = mundo.revelar_ballon()
    assert ctx["tela"]["ballon_dor"] and ctx["tela"]["passo"] == "vencedor"


@when("o co-host avança a revelação")
def _avanca(mundo):
    assert mundo.avancar().status_code == 200


@then("o telão continua mostrando o Ballon D'or")
def _continua(mundo, ctx):
    assert mundo.telao() == ctx["tela"]
