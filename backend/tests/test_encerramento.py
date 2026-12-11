"""d7 › R18: encerrar a edição e anonimizar votos (#19)."""

from sqlalchemy import func, select

from backend.models import Categoria, Indicado, Resultado, Voto, VotoDesempate


def _cena(api):
    eid = api.post("/admin/edicoes", json={"ano": 2026}).json()["id"]
    pid = {
        n: api.post("/admin/pessoas", json={"nome": n}).json()["id"]
        for n in ("Ana", "Bruno", "Caio")
    }
    for pessoa_id in pid.values():
        api.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": pessoa_id})
    c = api.post(
        f"/admin/edicoes/{eid}/categorias",
        json={
            "nome": "Melhor meme",
            "indicados": [{"pessoa_id": pid["Bruno"]}, {"pessoa_id": pid["Caio"]}],
        },
    ).json()
    api.patch(f"/admin/categorias/{c['id']}", json={"estado": "aberta"})
    links = {
        l["nome"]: {"Authorization": f"Bearer {l['token']}"}
        for l in api.post(f"/admin/edicoes/{eid}/links").json()
    }
    return eid, c, links


def _contagem(db, cid):
    return dict(
        db.execute(
            select(Indicado.nome, func.count(Voto.id))
            .join(Voto, Voto.indicado_id == Indicado.id)
            .where(Voto.categoria_id == cid)
            .group_by(Indicado.nome)
        ).all()
    )


def test_encerrar_a_edicao_nao_apaga_dados(api, db):
    eid, c, links = _cena(api)
    ids = [i["id"] for i in c["indicados"]]
    api.put(f"/cedula/votos/{c['id']}", json={"indicados": ids}, headers=links["Ana"])
    antes = {
        m: db.scalar(select(func.count()).select_from(m))
        for m in (Categoria, Indicado, Voto, Resultado)
    }

    r = api.post(f"/admin/edicoes/{eid}/encerrar")
    assert r.status_code == 200 and r.json()["encerrada"]
    assert {m: db.scalar(select(func.count()).select_from(m)) for m in antes} == antes
    # O link deixa de valer, mas nada some.
    assert api.get("/cedula", headers=links["Ana"]).status_code == 401
    assert api.get(f"/admin/edicoes/{eid}").json()["encerrada"]


def test_anonimizar_votos_mantem_os_totais(api, db):
    eid, c, links = _cena(api)
    bruno, caio = (i["id"] for i in c["indicados"])
    for quem, alvos in (("Ana", [bruno, caio]), ("Caio", [bruno]), ("Bruno", [caio])):
        api.put(
            f"/cedula/votos/{c['id']}", json={"indicados": alvos}, headers=links[quem]
        ).raise_for_status()
    antes = _contagem(db, c["id"])

    assert (
        api.post(f"/admin/edicoes/{eid}/anonimizar").status_code == 409
    )  # só depois de encerrar
    api.post(f"/admin/edicoes/{eid}/encerrar")
    assert api.post(f"/admin/edicoes/{eid}/anonimizar").status_code == 200

    assert (
        db.scalar(
            select(func.count()).select_from(Voto).where(Voto.token_hash.is_not(None))
        )
        == 0
    )
    assert _contagem(db, c["id"]) == antes == {"Bruno": 2, "Caio": 2}


def test_anonimizar_alcanca_o_desempate(api, db):
    from backend.models import Desempate

    eid, c, _ = _cena(api)
    bruno = c["indicados"][0]["id"]
    d = Desempate(categoria_id=c["id"], empatados=[bruno])
    db.add(d)
    db.flush()
    db.add(VotoDesempate(desempate_id=d.id, token_hash="a" * 64, indicado_id=bruno))
    db.flush()
    api.post(f"/admin/edicoes/{eid}/encerrar")
    api.post(f"/admin/edicoes/{eid}/anonimizar")
    assert db.scalar(select(VotoDesempate.token_hash)) is None
