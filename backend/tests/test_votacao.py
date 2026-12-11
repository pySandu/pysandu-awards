import pytest
from sqlalchemy import func, select

from backend.models import Voto


@pytest.fixture
def cena(api):
    """Ana tem link; "Melhor meme" (Bruno, Caio) e "Mais atrasado" (Ana, Bruno) abertas."""
    eid = api.post("/admin/edicoes", json={"ano": 2026}).json()["id"]
    p = {
        n: api.post("/admin/pessoas", json={"nome": n}).json()["id"]
        for n in ("Ana", "Bruno", "Caio", "Dani", "Edu")
    }

    def categoria(nome, nomes=(), estado="aberta", **kw):
        c = api.post(
            f"/admin/edicoes/{eid}/categorias",
            json={
                "nome": nome,
                "indicados": [{"pessoa_id": p[n]} for n in nomes],
                **kw,
            },
        ).json()
        if estado != "nao_aberta":
            api.patch(f"/admin/categorias/{c['id']}", json={"estado": estado})
        return {"id": c["id"], **{i["nome"]: i["id"] for i in c["indicados"]}}

    cats = {
        "meme": categoria("Melhor meme", ("Bruno", "Caio")),
        "atrasado": categoria("Mais atrasado", ("Ana", "Bruno")),
        "frase": categoria("Frase do ano", texto_livre=True),
        "mico": categoria("Mico da noite", ("Bruno",), estado="nao_aberta"),
        "piada": categoria("Melhor piada", ("Bruno", "Caio", "Dani", "Edu")),
    }
    v = api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": p["Ana"]}).json()
    token = api.post(f"/admin/edicoes/{eid}/links").json()[0]["token"]
    return {
        "eid": eid,
        "cats": cats,
        "votante": v,
        "auth": {"Authorization": f"Bearer {token}"},
    }


def _votar(api, cena, cat, headers=None, **body):
    return api.put(
        f"/cedula/votos/{cena['cats'][cat]['id']}",
        json=body,
        headers=headers or cena["auth"],
    )


def _total(db):
    return db.scalar(select(func.count()).select_from(Voto))


def test_abrir_o_link_sem_cadastro(api, cena):
    api.headers.pop("Authorization")  # sem sessão de admin
    cedula = api.get("/cedula", headers=cena["auth"]).json()
    assert cedula["nome"] == "Ana" and cedula["ano"] == 2026
    assert [c["nome"] for c in cedula["categorias"]] == [
        "Melhor meme",
        "Mais atrasado",
        "Frase do ano",
        "Melhor piada",
    ]
    assert "votos" not in str(cedula).lower().replace("'voto'", "")


def test_voto_salvo_antes_da_proxima_categoria(api, cena, db):
    meme = cena["cats"]["meme"]
    assert (
        _votar(api, cena, "meme", indicados=[meme["Bruno"], meme["Caio"]]).status_code
        == 200
    )
    votos = db.scalars(
        select(Voto).where(Voto.categoria_id == meme["id"]).order_by(Voto.posicao)
    ).all()
    assert [(v.posicao, v.indicado_id) for v in votos] == [
        (1, meme["Bruno"]),
        (2, meme["Caio"]),
    ]


def test_retomar_a_votacao_depois(api, cena):
    _votar(
        api,
        cena,
        "meme",
        indicados=[cena["cats"]["meme"]["Caio"], cena["cats"]["meme"]["Bruno"]],
    )
    cats = {
        c["nome"]: c["voto"]
        for c in api.get("/cedula", headers=cena["auth"]).json()["categorias"]
    }
    assert cats["Melhor meme"] == {
        "indicados": [cena["cats"]["meme"]["Caio"], cena["cats"]["meme"]["Bruno"]],
        "texto": None,
    }
    assert cats["Mais atrasado"] is None


def test_trocar_o_voto(api, cena, db):
    meme = cena["cats"]["meme"]
    _votar(api, cena, "meme", indicados=[meme["Bruno"], meme["Caio"]])
    _votar(api, cena, "meme", indicados=[meme["Caio"], meme["Bruno"]])
    votos = db.scalars(select(Voto).where(Voto.categoria_id == meme["id"])).all()
    assert sorted((v.posicao, v.indicado_id) for v in votos) == [
        (1, meme["Caio"]),
        (2, meme["Bruno"]),
    ]


def test_voto_recusado_token_inexistente(api, cena, db):
    r = _votar(
        api,
        cena,
        "meme",
        {"Authorization": "Bearer nao-existe"},
        indicados=[cena["cats"]["meme"]["Bruno"], cena["cats"]["meme"]["Caio"]],
    )
    assert r.status_code == 401 and _total(db) == 0


def test_voto_recusado_link_reemitido(api, cena, db):
    _votar(
        api,
        cena,
        "meme",
        indicados=[cena["cats"]["meme"]["Bruno"], cena["cats"]["meme"]["Caio"]],
    )
    api.post(f"/admin/votantes/{cena['votante']['id']}/reemitir")
    r = _votar(
        api,
        cena,
        "meme",
        indicados=[cena["cats"]["meme"]["Caio"], cena["cats"]["meme"]["Bruno"]],
    )
    assert r.status_code == 401
    assert (
        db.scalar(select(Voto.indicado_id).where(Voto.posicao == 1))
        == (cena["cats"]["meme"]["Bruno"])
    )


@pytest.mark.parametrize("estado", ["fechada", "nao_aberta"])
def test_voto_recusado_categoria_nao_aberta(api, cena, db, estado):
    api.patch(
        f"/admin/categorias/{cena['cats']['meme']['id']}", json={"estado": estado}
    )
    r = _votar(
        api,
        cena,
        "meme",
        indicados=[cena["cats"]["meme"]["Bruno"], cena["cats"]["meme"]["Caio"]],
    )
    assert r.status_code == 409 and _total(db) == 0


def test_amigo_indicado_nao_ve_a_si_mesmo(api, cena):
    cats = {
        c["nome"]: c
        for c in api.get("/cedula", headers=cena["auth"]).json()["categorias"]
    }
    assert [i["nome"] for i in cats["Mais atrasado"]["indicados"]] == ["Bruno"]


def test_autovoto_enviado_direto_a_api(api, cena, db):
    r = _votar(api, cena, "atrasado", indicados=[cena["cats"]["atrasado"]["Ana"]])
    assert r.status_code == 422 and _total(db) == 0


def test_texto_livre(api, cena, db):
    assert (
        _votar(api, cena, "frase", texto="  Bora que bora  ").json()["texto"]
        == "Bora que bora"
    )
    assert _votar(api, cena, "frase", texto="Já tô chegando").status_code == 200
    assert db.scalars(select(Voto.texto)).all() == ["Já tô chegando"]


@pytest.mark.parametrize(
    "cat,body",
    [
        ("frase", {"texto": "   "}),
        ("frase", {"texto": "x" * 281}),
        ("frase", {"indicados": [1]}),
        ("meme", {"texto": "Bruno"}),
        ("meme", {"indicados": [999999]}),
        ("meme", {}),
    ],
)
def test_voto_do_tipo_errado_recusado(api, cena, db, cat, body):
    assert _votar(api, cena, cat, **body).status_code == 422 and _total(db) == 0


def test_indicado_de_outra_categoria_recusado(api, cena, db):
    meme, atrasado = cena["cats"]["meme"], cena["cats"]["atrasado"]
    r = _votar(api, cena, "meme", indicados=[meme["Bruno"], atrasado["Bruno"]])
    assert r.status_code == 422 and _total(db) == 0


def test_ballon_dor_e_outra_edicao_nao_recebem_voto(api, cena, db):
    detalhe = api.get(f"/admin/edicoes/{cena['eid']}").json()
    bd = next(c["id"] for c in detalhe["categorias"] if c["ballon_dor"])
    assert (
        api.put(
            f"/cedula/votos/{bd}", json={"indicados": [1]}, headers=cena["auth"]
        ).status_code
        == 404
    )
    e27 = api.post("/admin/edicoes", json={"ano": 2027}).json()["id"]
    outra = api.post(
        f"/admin/edicoes/{e27}/categorias",
        json={"nome": "Melhor meme", "indicados": [{"nome": "x"}]},
    ).json()
    api.patch(f"/admin/categorias/{outra['id']}", json={"estado": "aberta"})
    r = api.put(
        f"/cedula/votos/{outra['id']}",
        json={"indicados": [outra["indicados"][0]["id"]]},
        headers=cena["auth"],
    )
    assert r.status_code == 404 and _total(db) == 0


def test_registro_do_voto_sem_identidade_legivel(api, cena, db):
    _votar(
        api,
        cena,
        "meme",
        indicados=[cena["cats"]["meme"]["Bruno"], cena["cats"]["meme"]["Caio"]],
    )
    voto = db.scalars(select(Voto).where(Voto.posicao == 1)).one()
    token = cena["auth"]["Authorization"].removeprefix("Bearer ")
    valores = {str(getattr(voto, c.key)) for c in Voto.__table__.columns}
    assert token not in valores and "Ana" not in valores
    assert len(voto.token_hash) == 64


def test_categoria_do_grupo_oferece_todos_menos_eu(api, cena, db):
    p = {pe["nome"]: pe["id"] for pe in api.get("/admin/pessoas").json()}
    for n in ("Caio", "Bruno"):
        api.post(f"/admin/edicoes/{cena['eid']}/votantes", json={"pessoa_id": p[n]})
    cat = api.post(
        f"/admin/edicoes/{cena['eid']}/categorias",
        json={"nome": "Mais chato", "grupo": True},
    ).json()
    api.patch(f"/admin/categorias/{cat['id']}", json={"estado": "aberta"})
    cats = {
        c["nome"]: c
        for c in api.get("/cedula", headers=cena["auth"]).json()["categorias"]
    }
    assert [i["nome"] for i in cats["Mais chato"]["indicados"]] == ["Bruno", "Caio"]
    eu = next(i["id"] for i in cat["indicados"] if i["pessoa_id"] == p["Ana"])
    r = api.put(
        f"/cedula/votos/{cat['id']}",
        json={
            "indicados": [eu, *(i["id"] for i in cat["indicados"] if i["id"] != eu)][:2]
        },
        headers=cena["auth"],
    )
    assert r.status_code == 422 and _total(db) == 0


# --- Top 3: 3 pontos para o 1º, 2 para o 2º, 1 para o 3º --------------------


def test_top_3_gravado_em_ordem(api, cena, db):
    piada = cena["cats"]["piada"]
    ordem = [piada["Dani"], piada["Bruno"], piada["Edu"]]
    r = _votar(api, cena, "piada", indicados=ordem)
    assert r.status_code == 200 and r.json() == {"indicados": ordem, "texto": None}
    votos = db.scalars(
        select(Voto).where(Voto.categoria_id == piada["id"]).order_by(Voto.posicao)
    ).all()
    assert [(v.posicao, v.indicado_id) for v in votos] == list(enumerate(ordem, 1))


@pytest.mark.parametrize("nomes", [("Bruno", "Caio"), ("Bruno", "Caio", "Dani", "Edu")])
def test_top_3_exige_tres_escolhas(api, cena, db, nomes):
    piada = cena["cats"]["piada"]
    r = _votar(api, cena, "piada", indicados=[piada[n] for n in nomes])
    assert r.status_code == 422 and _total(db) == 0


def test_top_3_sem_repetir_indicado(api, cena, db):
    piada = cena["cats"]["piada"]
    r = _votar(api, cena, "piada", indicados=[piada["Bruno"]] * 3)
    assert r.status_code == 422 and _total(db) == 0


def test_menos_de_tres_opcoes_pede_todas(api, cena, db):
    # Ana não vota em si: em "Mais atrasado" só sobra o Bruno.
    meme, atrasado = cena["cats"]["meme"], cena["cats"]["atrasado"]
    assert _votar(api, cena, "meme", indicados=[meme["Bruno"]]).status_code == 422
    assert (
        _votar(api, cena, "atrasado", indicados=[atrasado["Bruno"]]).status_code == 200
    )
