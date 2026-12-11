import hashlib

from sqlalchemy import func, select

from backend.models import Votante, Voto


def _edicao(api, ano=2026):
    return api.post("/admin/edicoes", json={"ano": ano}).json()["id"]


def _pessoa(api, nome):
    return api.post("/admin/pessoas", json={"nome": nome}).json()["id"]


def _categoria(api, edicao_id, nome, indicados=(), **kw):
    r = api.post(
        f"/admin/edicoes/{edicao_id}/categorias",
        json={"nome": nome, "indicados": list(indicados), **kw},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_edicao_nasce_com_ballon_dor(api):
    eid = _edicao(api)
    cats = api.get(f"/admin/edicoes/{eid}").json()["categorias"]
    assert [(c["nome"], c["ballon_dor"]) for c in cats] == [("Ballon D'or", True)]
    assert api.post("/admin/edicoes", json={"ano": 2026}).status_code == 409


def test_ballon_dor_nao_abre_nem_apaga(api):
    eid = _edicao(api)
    bd = api.get(f"/admin/edicoes/{eid}").json()["categorias"][0]["id"]
    assert (
        api.patch(f"/admin/categorias/{bd}", json={"estado": "aberta"}).status_code
        == 422
    )
    assert api.delete(f"/admin/categorias/{bd}").status_code == 422


def test_cadastrar_categoria_com_indicados_pessoa(api):
    eid = _edicao(api)
    _pessoa(api, "Ana")
    bruno, caio = _pessoa(api, "Bruno"), _pessoa(api, "Caio")
    cat = _categoria(
        api, eid, "Melhor meme", [{"pessoa_id": bruno}, {"pessoa_id": caio}]
    )
    assert [i["nome"] for i in cat["indicados"]] == ["Bruno", "Caio"]
    assert cat["estado"] == "nao_aberta"
    nomes = [c["nome"] for c in api.get(f"/admin/edicoes/{eid}").json()["categorias"]]
    assert "Melhor meme" in nomes


def test_cadastrar_indicado_que_nao_e_pessoa(api):
    eid = _edicao(api)
    cat = _categoria(api, eid, "Momento do ano", [{"nome": "Churrasco de março"}])
    assert cat["indicados"][0]["pessoa_id"] is None


def test_indicado_exige_pessoa_ou_nome(api):
    eid = _edicao(api)
    r = api.post(
        f"/admin/edicoes/{eid}/categorias",
        json={"nome": "X", "indicados": [{"pessoa_id": 1, "nome": "Ana"}]},
    )
    assert r.status_code == 422


def test_texto_livre_sem_indicados(api):
    eid = _edicao(api)
    assert _categoria(api, eid, "Frase do ano", texto_livre=True)["texto_livre"]
    r = api.post(
        f"/admin/edicoes/{eid}/categorias",
        json={"nome": "Outra", "texto_livre": True, "indicados": [{"nome": "x"}]},
    )
    assert r.status_code == 422


def test_pessoa_indicada_em_dois_anos(api):
    e26, e27 = _edicao(api, 2026), _edicao(api, 2027)
    ana = _pessoa(api, "Ana")
    a = _categoria(api, e26, "Melhor meme", [{"pessoa_id": ana}])
    b = _categoria(api, e27, "Melhor meme", [{"pessoa_id": ana}])
    assert a["indicados"][0]["pessoa_id"] == b["indicados"][0]["pessoa_id"] == ana
    assert [p["nome"] for p in api.get("/admin/pessoas").json()] == ["Ana"]


def test_abrir_e_fechar_categoria(api):
    eid = _edicao(api)
    cat = _categoria(api, eid, "Mico da noite", [{"nome": "x"}])
    r = api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "aberta"})
    assert r.json()["estado"] == "aberta"
    r = api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "fechada"})
    assert r.json()["estado"] == "fechada"
    assert (
        api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "x"}).status_code
        == 422
    )


def test_gerar_os_links_da_edicao(api, db):
    eid = _edicao(api)
    for n in range(26):
        api.post(
            f"/admin/edicoes/{eid}/votantes",
            json={"pessoa_id": _pessoa(api, f"P{n:02}")},
        )
    links = api.post(f"/admin/edicoes/{eid}/links").json()
    tokens = [link["token"] for link in links]
    assert len(tokens) == 26 == len(set(tokens))
    hashes = set(db.scalars(select(Votante.token_hash).where(Votante.edicao_id == eid)))
    assert hashes == {hashlib.sha256(t.encode()).hexdigest() for t in tokens}
    # Gerar de novo não troca links já enviados.
    assert api.post(f"/admin/edicoes/{eid}/links").json() == []


def test_votante_unico_e_remocao(api):
    eid = _edicao(api)
    ana = _pessoa(api, "Ana")
    v = api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana}).json()
    assert v["tem_link"] is False
    assert (
        api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana}).status_code
        == 409
    )
    api.post(f"/admin/edicoes/{eid}/links")
    assert api.delete(f"/admin/votantes/{v['id']}").status_code == 409


def _cenario_voto(api):
    eid = _edicao(api)
    ana, bruno = _pessoa(api, "Ana"), _pessoa(api, "Bruno")
    cat = _categoria(api, eid, "Melhor meme", [{"pessoa_id": bruno}, {"nome": "Caio"}])
    api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "aberta"})
    v = api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana}).json()
    token = api.post(f"/admin/edicoes/{eid}/links").json()[0]["token"]
    api.put(
        f"/cedula/votos/{cat['id']}",
        json={"indicados": [i["id"] for i in cat["indicados"]]},
        headers={"Authorization": f"Bearer {token}"},
    ).raise_for_status()
    return eid, cat, v, token


def test_link_de_um_amigo_vazou(api):
    _, cat, v, antigo = _cenario_voto(api)
    novo = api.post(f"/admin/votantes/{v['id']}/reemitir").json()["token"]
    assert (
        api.get("/cedula", headers={"Authorization": f"Bearer {antigo}"}).status_code
        == 401
    )
    cedula = api.get("/cedula", headers={"Authorization": f"Bearer {novo}"}).json()
    assert cedula["categorias"][0]["voto"]["indicados"] == [
        i["id"] for i in cat["indicados"]
    ]


def test_apagar_com_votos_e_recusado(api, db):
    _, cat, _, _ = _cenario_voto(api)
    assert api.delete(f"/admin/categorias/{cat['id']}").status_code == 409
    assert (
        api.delete(f"/admin/indicados/{cat['indicados'][0]['id']}").status_code == 409
    )
    # Uma linha por posição do top de Ana (Bruno, Caio).
    assert db.scalar(select(func.count()).select_from(Voto)) == 2


def test_host_nao_ve_votos_individuais(api):
    eid, _, _, token = _cenario_voto(api)
    respostas = [
        api.get(p).text
        for p in ("/admin/edicoes", f"/admin/edicoes/{eid}", "/admin/pessoas")
    ]
    hash_ = hashlib.sha256(token.encode()).hexdigest()
    for texto in respostas:
        assert hash_ not in texto and token not in texto
        assert "token" not in texto and "voto" not in texto


def _votante(api, eid, pessoa_id):
    return api.post(
        f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": pessoa_id}
    ).json()


def test_categoria_do_grupo_indica_os_votantes(api):
    eid = _edicao(api)
    ana, bruno, caio = (_pessoa(api, n) for n in ("Ana", "Bruno", "Caio"))
    for p in (bruno, ana):
        _votante(api, eid, p)
    cat = _categoria(api, eid, "Mais atrasado", grupo=True)
    assert cat["grupo"] and {i["pessoa_id"] for i in cat["indicados"]} == {ana, bruno}
    r = api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana})
    assert r.status_code == 409
    # Quem entra depois passa a ser indicado em toda categoria do grupo.
    _votante(api, eid, caio)
    detalhe = api.get(f"/admin/edicoes/{eid}").json()
    grupo = next(c for c in detalhe["categorias"] if c["id"] == cat["id"])
    assert {i["pessoa_id"] for i in grupo["indicados"]} == {ana, bruno, caio}


def test_categoria_do_grupo_nao_aceita_indicados_escolhidos(api):
    eid = _edicao(api)
    _votante(api, eid, _pessoa(api, "Ana"))
    cat = _categoria(api, eid, "Mais atrasado", grupo=True)
    assert (
        api.post(
            f"/admin/categorias/{cat['id']}/indicados", json={"nome": "x"}
        ).status_code
        == 422
    )
    assert (
        api.delete(f"/admin/indicados/{cat['indicados'][0]['id']}").status_code == 422
    )
    for body in (
        {"nome": "A", "grupo": True, "texto_livre": True},
        {"nome": "B", "grupo": True, "indicados": [{"nome": "x"}]},
    ):
        assert (
            api.post(f"/admin/edicoes/{eid}/categorias", json=body).status_code == 422
        )


def test_sair_do_grupo_tira_das_categorias(api):
    eid = _edicao(api)
    ana, bruno = _pessoa(api, "Ana"), _pessoa(api, "Bruno")
    _votante(api, eid, ana)
    v = _votante(api, eid, bruno)
    cat = _categoria(api, eid, "Mais atrasado", grupo=True)
    assert api.delete(f"/admin/votantes/{v['id']}").status_code == 204
    detalhe = api.get(f"/admin/edicoes/{eid}").json()
    grupo = next(c for c in detalhe["categorias"] if c["id"] == cat["id"])
    assert [i["pessoa_id"] for i in grupo["indicados"]] == [ana]


def test_votado_no_grupo_nao_sai(api):
    eid = _edicao(api)
    ana, dani = _pessoa(api, "Ana"), _pessoa(api, "Dani")
    _votante(api, eid, ana)
    dani_v = _votante(api, eid, dani)
    cat = _categoria(api, eid, "Mais atrasado", grupo=True)
    api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "aberta"})
    token = api.post(f"/admin/edicoes/{eid}/links").json()
    ana_token = next(link["token"] for link in token if link["nome"] == "Ana")
    alvo = next(i["id"] for i in cat["indicados"] if i["pessoa_id"] == dani)
    api.put(
        f"/cedula/votos/{cat['id']}",
        json={"indicados": [alvo]},
        headers={"Authorization": f"Bearer {ana_token}"},
    ).raise_for_status()
    # Dani já tem link, e também recebeu voto: não pode sair.
    assert api.delete(f"/admin/votantes/{dani_v['id']}").status_code == 409


def test_renomear_pessoa_atualiza_indicacoes(api):
    eid = _edicao(api)
    ana = _pessoa(api, "Ana")
    cat = _categoria(api, eid, "Melhor meme", [{"pessoa_id": ana}])
    assert (
        api.patch(f"/admin/pessoas/{ana}", json={"nome": "Ana Paula"}).status_code
        == 200
    )
    detalhe = api.get(f"/admin/edicoes/{eid}").json()
    indicados = next(c for c in detalhe["categorias"] if c["id"] == cat["id"])[
        "indicados"
    ]
    assert indicados[0]["nome"] == "Ana Paula"


def test_remover_pessoa(api):
    ana = _pessoa(api, "Ana")
    assert api.delete(f"/admin/pessoas/{ana}").status_code == 204
    assert api.get("/admin/pessoas").json() == []
    assert api.delete(f"/admin/pessoas/{ana}").status_code == 404


def test_nao_remove_pessoa_que_participa_de_edicao(api):
    eid = _edicao(api)
    ana = _pessoa(api, "Ana")
    api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana})
    assert api.delete(f"/admin/pessoas/{ana}").status_code == 409


def test_nao_remove_pessoa_indicada(api):
    eid = _edicao(api)
    ana = _pessoa(api, "Ana")
    _categoria(api, eid, "Melhor meme", [{"pessoa_id": ana}])
    assert api.delete(f"/admin/pessoas/{ana}").status_code == 409


# --- Ordem das categorias ---------------------------------------------------


def _ordem(api, eid):
    return [c["nome"] for c in api.get(f"/admin/edicoes/{eid}").json()["categorias"]]


def test_reordenar_categorias(api):
    eid = _edicao(api)
    ids = {n: _categoria(api, eid, n, texto_livre=True)["id"] for n in "ABC"}
    assert _ordem(api, eid) == ["A", "B", "C", "Ballon D'or"]
    r = api.put(
        f"/admin/edicoes/{eid}/ordem",
        json={"categorias": [ids["C"], ids["A"], ids["B"]]},
    )
    assert r.status_code == 200
    # O Ballon D'or fica sempre por último.
    assert _ordem(api, eid) == ["C", "A", "B", "Ballon D'or"]
    # Nova categoria entra no fim.
    _categoria(api, eid, "D", texto_livre=True)
    assert _ordem(api, eid) == ["C", "A", "B", "D", "Ballon D'or"]


def test_reordenar_exige_todas_as_categorias_da_edicao(api):
    eid = _edicao(api)
    a = _categoria(api, eid, "A", texto_livre=True)["id"]
    b = _categoria(api, eid, "B", texto_livre=True)["id"]
    outra = _categoria(api, _edicao(api, 2027), "X", texto_livre=True)["id"]
    for ids in ([a], [a, a], [b, a, outra], [b, outra]):
        r = api.put(f"/admin/edicoes/{eid}/ordem", json={"categorias": ids})
        assert r.status_code == 422, ids
    assert _ordem(api, eid) == ["A", "B", "Ballon D'or"]


def test_ordem_vale_na_cedula_e_na_revelacao(api):
    eid = _edicao(api)
    ana, bruno = _pessoa(api, "Ana"), _pessoa(api, "Bruno")
    api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": ana})
    ids = {}
    for n in "AB":
        c = _categoria(api, eid, n, [{"pessoa_id": bruno}])
        api.patch(f"/admin/categorias/{c['id']}", json={"estado": "aberta"})
        ids[n] = (c["id"], c["indicados"][0]["id"])
    api.put(
        f"/admin/edicoes/{eid}/ordem", json={"categorias": [ids["B"][0], ids["A"][0]]}
    )
    auth = {
        "Authorization": f"Bearer {api.post(f'/admin/edicoes/{eid}/links').json()[0]['token']}"
    }
    assert [
        c["nome"] for c in api.get("/cedula", headers=auth).json()["categorias"]
    ] == ["B", "A"]
    for cid, alvo in ids.values():
        api.put(f"/cedula/votos/{cid}", json={"indicados": [alvo]}, headers=auth)
    controle = api.get(f"/admin/edicoes/{eid}/revelacao").json()
    assert [p["nome"] for p in controle["pendentes"]] == ["B", "A"]
    r = api.post(
        f"/admin/edicoes/{eid}/revelacao/avancar",
        json={"revelando_id": None, "passo": None},
    )
    assert r.json()["tela"]["categoria"] == "B"
