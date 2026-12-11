from mundo import feature, nomes
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from backend.models import Votante
from backend.votacao import hash_token

scenarios(feature("d1-admin-ui.feature"))


# --- Contexto ----------------------------------------------------------------


@given("que o host entrou na Admin UI com a senha de admin")
def _host_entrou(api):
    assert api.get("/admin/sessao").json() == {"autenticado": True}


@given(parsers.parse('a edição "{ano:d}" está cadastrada'))
def _edicao(mundo, ano):
    mundo.edicao(ano)


# --- R20 ---------------------------------------------------------------------


@given("que ninguém está autenticado")
def _anonimo(api):
    api.headers.pop("Authorization")


@when(parsers.parse("alguém abre a {tela} informando {senha}"))
def _abre_sem_acesso(api, mundo, ctx, tela, senha):
    destino = {
        "Admin UI": "/admin/edicoes",
        "Live Control UI": f"/admin/edicoes/{mundo.eid}/revelacao",
    }[tela]
    headers = {}
    if senha == "uma senha errada":
        assert api.post("/admin/login", json={"senha": "errada"}).status_code == 401
        headers = {"Authorization": "Bearer errada"}
    ctx["resp"] = api.get(destino, headers=headers)


@then("o acesso é negado")
def _negado(ctx):
    assert ctx["resp"].status_code == 401


@then("nenhum dado da edição é exibido")
def _sem_dados(ctx):
    assert "2026" not in ctx["resp"].text and "ano" not in ctx["resp"].text


@when(parsers.parse('"{nome}" abre a Admin UI usando o token do seu link de votação'))
def _amigo_abre_admin(api, mundo, ctx, nome):
    mundo.votante(nome)
    ctx["resp"] = api.get("/admin/edicoes", headers=mundo.headers(nome))


# --- R8 ----------------------------------------------------------------------


@given(parsers.parse("as pessoas {lista} cadastradas"))
def _pessoas(mundo, lista):
    for n in nomes(lista):
        mundo.pessoa(n)


@when(parsers.parse('o host cria a categoria "{cat}" com os indicados {lista}'))
def _cria_categoria(mundo, cat, lista):
    mundo.categoria(cat, indicados=nomes(lista), estado="nao_aberta")


@then(
    parsers.parse(
        'a edição "{ano:d}" passa a ter a categoria "{cat}" com {n:d} indicados'
    )
)
def _tem_categoria(mundo, ano, cat, n):
    [c] = [c for c in mundo.detalhe(ano)["categorias"] if c["nome"] == cat]
    assert len(c["indicados"]) == n
    assert all(i["pessoa_id"] is not None for i in c["indicados"])


@given(parsers.parse('{lista} votantes da edição "{ano:d}"'))
def _votantes(mundo, lista, ano):
    for n in nomes(lista):
        mundo.votante(n, ano)


@when(parsers.parse('o host cria a categoria "{cat}" para todo o grupo'))
def _cria_grupo(mundo, cat):
    mundo.categoria(cat, grupo=True, estado="nao_aberta")


def _indicados(mundo, cat):
    [c] = [c for c in mundo.detalhe()["categorias"] if c["nome"] == cat]
    return [i["nome"] for i in c["indicados"]]


@then(parsers.parse('os indicados de "{cat}" são {lista}'))
def _indicados_sao(mundo, cat, lista):
    assert sorted(_indicados(mundo, cat)) == sorted(nomes(lista))


@then(parsers.parse('quem passar a votar na edição também vira indicado em "{cat}"'))
def _novo_votante_vira_indicado(mundo, cat):
    mundo.votante("Dani")
    assert "Dani" in _indicados(mundo, cat)


@when(parsers.parse('o host cria a categoria "{cat}" com o indicado "{indicado}"'))
def _cria_avulso(mundo, cat, indicado):
    mundo.categoria(cat, avulsos=[indicado], estado="nao_aberta")


@then(parsers.parse('"{nome}" é salvo como indicado sem vínculo com pessoa'))
def _avulso(mundo, nome):
    [c] = [c for c in mundo.detalhe()["categorias"] if not c["ballon_dor"]]
    [i] = c["indicados"]
    assert i["nome"] == nome and i["pessoa_id"] is None


# --- R9 ----------------------------------------------------------------------


@given(parsers.parse('{n:d} amigos votantes cadastrados na edição "{ano:d}"'))
def _n_votantes(mundo, n, ano):
    for k in range(n):
        r = mundo.api.post(
            f"/admin/edicoes/{mundo.edicao(ano)}/votantes",
            json={"pessoa_id": mundo.pessoa(f"Amigo {k}")},
        )
        assert r.status_code == 201


@when("o host gera os links de votação")
def _gera_links(mundo, ctx):
    ctx["links"] = mundo.gerar_links()


@then(parsers.parse("existem exatamente {n:d} links, um por amigo"))
def _n_links(ctx, n):
    assert len(ctx["links"]) == n
    assert len({link["votante_id"] for link in ctx["links"]}) == n


@then("nenhum token se repete")
def _tokens_unicos(ctx):
    tokens = [link["token"] for link in ctx["links"]]
    assert len(set(tokens)) == len(tokens)


@then("o sistema guarda apenas o hash de cada token")
def _so_hash(db, ctx):
    guardados = set(db.scalars(select(Votante.token_hash)))
    tokens = {link["token"] for link in ctx["links"]}
    assert guardados == {hash_token(t) for t in tokens}
    assert not guardados & tokens


# --- R7 ----------------------------------------------------------------------


@given(
    parsers.parse(
        'que "{nome}" votou em "{alvo}" na categoria "{cat}" pelo link antigo'
    )
)
def _votou_pelo_antigo(mundo, ctx, nome, alvo, cat):
    mundo.votante(nome)
    mundo.categoria(cat, indicados=[alvo, "Caio"], estado="aberta")
    ctx["antigo"] = mundo.tokens[nome]
    assert mundo.votar(nome, cat, alvo).status_code == 200


@when(parsers.parse('o host reemite o link de "{nome}"'))
def _reemite(mundo, ctx, nome):
    votante = next(v for v in mundo.detalhe()["votantes"] if v["nome"] == nome)
    r = mundo.api.post(f"/admin/votantes/{votante['id']}/reemitir")
    assert r.status_code == 200
    mundo.tokens[nome] = r.json()["token"]


@then(parsers.parse('o link antigo de "{nome}" é recusado'))
def _antigo_recusado(mundo, ctx, nome):
    r = mundo.cedula(headers={"Authorization": f"Bearer {ctx['antigo']}"})
    assert r.status_code == 401


@then(
    parsers.parse(
        'pelo link novo "{nome}" vê seu voto em "{alvo}" na categoria "{cat}"'
    )
)
def _voto_mantido(mundo, nome, alvo, cat):
    [c] = [c for c in mundo.cedula(nome).json()["categorias"] if c["nome"] == cat]
    assert c["voto"]["indicados"][0] == mundo.cat(cat)["indicados"][alvo]


# --- R10 ---------------------------------------------------------------------


@given(parsers.parse('a categoria "{cat}" aberta'))
def _aberta(mundo, cat):
    mundo.categoria(cat, indicados=["Bruno", "Caio"], estado="aberta")
    mundo.votante("Ana")


@when(parsers.parse('o host fecha a categoria "{cat}"'))
def _fecha(mundo, cat):
    mundo.estado(cat, "fechada")


@then(parsers.parse('novos votos em "{cat}" são recusados'))
def _votos_recusados(mundo, cat):
    r = mundo.votar("Ana", cat, "Bruno")
    assert r.status_code == 409


@given("que a cerimônia já começou")
def _cerimonia_comecou(mundo):
    mundo.categoria("Abertura", votos={"Bruno": 2, "Caio": 1})
    assert mundo.iniciar("Abertura").status_code == 200
    mundo.votante("Ana")


@given(parsers.parse('a categoria "{cat}" ainda não foi aberta'))
def _nao_aberta(mundo, cat):
    mundo.categoria(cat, indicados=["Bruno", "Caio"], estado="nao_aberta")
    assert mundo.cedula("Ana").json()["categorias"] == []


@when(parsers.parse('o host abre a categoria "{cat}"'))
def _abre(mundo, cat):
    mundo.estado(cat, "aberta")


@then(parsers.parse('os amigos votantes passam a ver "{cat}" na cédula'))
def _ve_na_cedula(mundo, cat):
    assert cat in [c["nome"] for c in mundo.cedula("Ana").json()["categorias"]]
