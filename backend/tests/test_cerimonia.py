"""Cenários de d3 (Live Control), d4 (telão), d5 (apuração) e d6 (desempate)."""

import itertools

import pytest
from sqlalchemy import select, update

from backend.models import (
    Categoria,
    Desempate,
    Indicado,
    Resultado,
    Voto,
    VotoDesempate,
)

_hash = (f"{n:064x}" for n in itertools.count())


class Cerimonia:
    def __init__(self, api, db):
        self.api, self.db = api, db
        self.eid = api.post("/admin/edicoes", json={"ano": 2026}).json()["id"]
        self.pessoas: dict[str, int] = {}
        self.cats: dict[str, dict] = {}

    def pessoa(self, nome):
        if nome not in self.pessoas:
            r = self.api.post("/admin/pessoas", json={"nome": nome})
            self.pessoas[nome] = r.json()["id"]
        return self.pessoas[nome]

    def categoria(self, nome, votos=None, estado="fechada", texto_livre=False):
        """votos: {"Bruno": 3, ...}; cada nome vira indicado-pessoa."""
        votos = votos or {}
        indicados = [{"pessoa_id": self.pessoa(n)} for n in votos]
        c = self.api.post(
            f"/admin/edicoes/{self.eid}/categorias",
            json={"nome": nome, "indicados": indicados, "texto_livre": texto_livre},
        ).json()
        self.api.patch(f"/admin/categorias/{c['id']}", json={"estado": estado})
        ids = {i["nome"]: i["id"] for i in c["indicados"]}
        for n, k in votos.items():
            self.votos(c["id"], k, indicado_id=ids[n])
        self.cats[nome] = {"id": c["id"], **ids}
        return c["id"]

    def votos(self, categoria_id, k, **valor):
        self.db.add_all(
            Voto(token_hash=next(_hash), categoria_id=categoria_id, **valor)
            for _ in range(k)
        )
        self.db.flush()

    def controle(self):
        return self.api.get(f"/admin/edicoes/{self.eid}/revelacao").json()

    def avancar(self, **body):
        c = self.controle()
        return self.api.post(
            f"/admin/edicoes/{self.eid}/revelacao/avancar",
            json={"revelando_id": c["revelando_id"], "passo": c["passo"], **body},
        )

    def iniciar(self, nome):
        return self.api.post(
            f"/admin/edicoes/{self.eid}/revelacao/iniciar",
            json={"categoria_id": self.cats[nome]["id"]},
        )

    def telao(self):
        return self.api.get("/ao-vivo").json()

    def revelar(self, nome):
        """Leva a categoria até o vencedor (ou até o empate)."""
        assert self.iniciar(nome).status_code == 200
        while self.controle()["passo"] not in ("vencedor", "empate"):
            assert self.avancar().status_code == 200

    def desempatar(self, votos):
        """Votos relâmpago direto no banco: {"Bruno": 10, ...}."""
        cat = (
            self.cats[self.telao()["categoria"]]
            if not self.telao()["ballon_dor"]
            else None
        )
        cid = cat["id"] if cat else self.controle()["ballon_id"]
        d = self.db.scalars(
            select(Desempate).where(Desempate.categoria_id == cid)
        ).one()
        por_nome = {self.db.get(Indicado, i).nome: i for i in d.empatados}
        for nome, k in votos.items():
            self.db.add_all(
                VotoDesempate(
                    desempate_id=d.id,
                    token_hash=next(_hash),
                    indicado_id=por_nome[nome],
                )
                for _ in range(k)
            )
        self.db.flush()


@pytest.fixture
def cer(api, db):
    return Cerimonia(api, db)


# --- d5: apuração e revelação ------------------------------------------------


def test_ninguem_ve_parciais_antes_da_revelacao(api, cer):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    ana = cer.pessoa("Ana")
    api.post(f"/admin/edicoes/{cer.eid}/votantes", json={"pessoa_id": ana})
    token = api.post(f"/admin/edicoes/{cer.eid}/links").json()[0]["token"]

    admin = api.get(f"/admin/edicoes/{cer.eid}").text
    assert '"votos"' not in admin and "vencedor" not in admin
    controle = cer.controle()
    assert controle["tela"]["vencedores"] == [] and controle["tela"]["indicados"] == []
    assert "Bruno" not in str(controle)
    api.headers.pop("Authorization")
    assert (
        "Melhor meme"
        not in api.get("/cedula", headers={"Authorization": f"Bearer {token}"}).text
    )
    assert api.get("/resultados").json() == []
    tela = api.get("/ao-vivo").json()
    assert tela["passo"] is None and not tela["indicados"] and not tela["vencedores"]


def test_resultado_disponivel_apos_a_revelacao(api, cer):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    cer.revelar("Melhor meme")
    [r] = api.get("/resultados").json()
    assert r["categoria"] == "Melhor meme"
    assert [v["nome"] for v in r["vencedores"]] == ["Bruno"]


def test_resultado_gravado_na_revelacao(api, cer, db):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    cer.revelar("Melhor meme")
    [r] = db.scalars(select(Resultado)).all()
    assert r.indicado_id == cer.cats["Melhor meme"]["Bruno"] and r.votos == 3
    assert r.revelado_em is not None


def test_resultado_gravado_nao_e_recalculado(api, cer, db):
    cid = cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    cer.revelar("Melhor meme")
    db.execute(update(Voto).where(Voto.categoria_id == cid).values(token_hash=None))
    db.execute(
        update(Voto)
        .where(Voto.categoria_id == cid)
        .values(indicado_id=cer.cats["Melhor meme"]["Caio"])
    )
    assert [v["nome"] for v in api.get("/resultados").json()[0]["vencedores"]] == [
        "Bruno"
    ]
    assert [v["nome"] for v in cer.telao()["vencedores"]] == ["Bruno"]


# --- d3: Live Control --------------------------------------------------------


def test_revelar_uma_categoria_passo_a_passo(cer):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    assert cer.telao()["passo"] is None

    cer.avancar()
    t = cer.telao()
    assert (t["passo"], t["categoria"], t["indicados"]) == (
        "categoria",
        "Melhor meme",
        [],
    )

    cer.avancar()
    t = cer.telao()
    assert (t["passo"], t["indicados"], t["vencedores"]) == (
        "indicados",
        ["Bruno", "Caio"],
        [],
    )

    cer.avancar()
    t = cer.telao()
    assert t["passo"] == "vencedor" and [v["nome"] for v in t["vencedores"]] == [
        "Bruno"
    ]


def test_avanco_repetido_nao_pula_passo(api, cer):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 1})
    cer.avancar()
    visto = cer.controle()
    corpo = {"revelando_id": visto["revelando_id"], "passo": visto["passo"]}
    url = f"/admin/edicoes/{cer.eid}/revelacao/avancar"
    assert api.post(url, json=corpo).status_code == 200
    assert api.post(url, json=corpo).status_code == 409
    assert cer.telao()["passo"] == "indicados"


def test_iniciar_a_revelacao_de_uma_categoria_ainda_aberta(api, cer):
    cid = cer.categoria("Mico da noite", {"Bruno": 1}, estado="aberta")
    assert cer.iniciar("Mico da noite").status_code == 200
    detalhe = api.get(f"/admin/edicoes/{cer.eid}").json()
    assert (
        next(c for c in detalhe["categorias"] if c["id"] == cid)["estado"] == "fechada"
    )
    assert cer.telao()["categoria"] == "Mico da noite"


def test_grupo_mostra_os_3_mais_votados_em_ordem_alfabetica(api, cer):
    cid = cer.categoria(
        "Mais atrasado", {"Eva": 5, "Caio": 4, "Ana": 2, "Bia": 2, "Dani": 1}
    )
    api.patch(f"/admin/categorias/{cid}", json={"estado": "fechada"})
    # Categoria comum mostra todos os indicados escolhidos; o grupo, só os finalistas.
    cer.db.get(Categoria, cid).grupo = True
    cer.db.flush()
    cer.iniciar("Mais atrasado")
    cer.avancar()
    assert cer.telao()["indicados"] == ["Ana", "Bia", "Caio", "Eva"]


def test_texto_livre_host_escolhe_as_respostas(api, cer):
    cid = cer.categoria("Frase do ano", texto_livre=True)
    cer.votos(cid, 2, texto="Bora!")
    cer.votos(cid, 1, texto="Partiu")
    cer.iniciar("Frase do ano")
    assert cer.controle()["respostas"] == ["Bora!", "Partiu"]
    assert cer.avancar(textos=["Inventada"]).status_code == 422
    assert cer.avancar(textos=["Partiu"]).status_code == 200
    t = cer.telao()
    assert t["passo"] == "vencedor" and [v["nome"] for v in t["vencedores"]] == [
        "Partiu"
    ]


def test_categoria_sem_voto_nao_e_revelada(cer):
    cer.categoria("Vazia")
    assert cer.iniciar("Vazia").status_code == 409
    assert cer.controle()["total"] == 0


# --- d3/d4/d5: Ballon D'or ---------------------------------------------------


def _vitorias(cer, **por_pessoa):
    """Cria e revela categorias até cada pessoa ter o número pedido de vitórias."""
    n = itertools.count()
    for nome, k in por_pessoa.items():
        for _ in range(k):
            cer.categoria(f"Cat {next(n)}", {nome: 2, "Zé": 1})
            cer.revelar(f"Cat {next(n) - 1}")


def test_ballon_dor_bloqueado_antes_do_fim(cer):
    cer.categoria("Melhor meme", {"Bruno": 2, "Caio": 1})
    cer.categoria("Mico da noite", {"Caio": 2, "Bruno": 1})
    cer.revelar("Melhor meme")
    c = cer.controle()
    assert not c["ballon_liberado"] and [p["nome"] for p in c["pendentes"]] == [
        "Mico da noite"
    ]
    r = cer.api.post(
        f"/admin/edicoes/{cer.eid}/revelacao/iniciar",
        json={"categoria_id": c["ballon_id"]},
    )
    assert r.status_code == 409 and "Mico da noite" in r.json()["detail"]


def test_ballon_dor_liberado_ao_final(cer):
    cer.categoria("Melhor meme", {"Bruno": 2, "Caio": 1})
    cer.revelar("Melhor meme")
    assert cer.controle()["ballon_liberado"]
    cer.avancar()
    t = cer.telao()
    assert (
        t["ballon_dor"]
        and t["categoria"] == "Ballon D'or"
        and t["passo"] == "categoria"
    )


def _revelar_ballon(cer):
    cer.avancar()
    assert cer.telao()["ballon_dor"]
    cer.avancar()
    cer.avancar()
    return cer.telao()


def test_maior_vencedor_da_noite(cer):
    _vitorias(cer, Bruno=5, Ana=3)
    t = _revelar_ballon(cer)
    assert t["vencedores"] == [{"nome": "Bruno", "vitorias": 5}]


def test_indicado_que_nao_e_pessoa_nao_concorre(api, cer):
    _vitorias(cer, Bruno=5)
    for k in range(6):
        c = api.post(
            f"/admin/edicoes/{cer.eid}/categorias",
            json={"nome": f"Rolê {k}", "indicados": [{"nome": "Churrasco de março"}]},
        ).json()
        api.patch(f"/admin/categorias/{c['id']}", json={"estado": "fechada"})
        cer.votos(c["id"], 1, indicado_id=c["indicados"][0]["id"])
        cer.cats[f"Rolê {k}"] = {"id": c["id"]}
        cer.revelar(f"Rolê {k}")
    assert [v["nome"] for v in _revelar_ballon(cer)["vencedores"]] == ["Bruno"]


def test_premio_dividido_conta_uma_vitoria_para_cada_vencedor(cer):
    _vitorias(cer, Bruno=4, Ana=4)
    cer.categoria("Melhor meme", {"Bruno": 2, "Caio": 2})
    cer.revelar("Melhor meme")
    cer.desempatar({"Bruno": 1, "Caio": 1})
    cer.avancar()  # fecha o desempate empatado: Bruno e Caio dividem
    assert _revelar_ballon(cer)["vencedores"] == [{"nome": "Bruno", "vitorias": 5}]


def test_empate_no_ballon_dor_vai_para_o_desempate_ao_vivo(cer):
    _vitorias(cer, Bruno=5, Ana=5)
    t = _revelar_ballon(cer)
    assert t["passo"] == "empate" and t["empatados"] == ["Ana", "Bruno"]
    cer.desempatar({"Ana": 3, "Bruno": 1})
    cer.avancar()
    assert cer.telao()["vencedores"] == [{"nome": "Ana", "vitorias": 5}]


def test_encerramento_da_cerimonia(cer):
    _vitorias(cer, Bruno=1)
    _revelar_ballon(cer)
    antes = cer.telao()
    assert cer.avancar().status_code == 200
    assert cer.telao() == antes


# --- d6: desempate -----------------------------------------------------------


@pytest.fixture
def empate(api, cer):
    cer.categoria("Melhor meme", {"Bruno": 3, "Caio": 3, "Dani": 1})
    for nome in ("Bruno", "Ana"):
        api.post(
            f"/admin/edicoes/{cer.eid}/votantes", json={"pessoa_id": cer.pessoa(nome)}
        )
    links = {
        l["nome"]: {"Authorization": f"Bearer {l['token']}"}
        for l in api.post(f"/admin/edicoes/{cer.eid}/links").json()
    }
    cer.revelar("Melhor meme")
    return links


def test_empate_abre_o_desempate(api, cer, empate):
    t = cer.telao()
    assert (
        t["passo"] == "empate"
        and t["empatados"] == ["Bruno", "Caio"]
        and not t["vencedores"]
    )
    d = api.get("/cedula", headers=empate["Ana"]).json()["desempate"]
    assert d["categoria"] == "Melhor meme"
    assert [i["nome"] for i in d["indicados"]] == ["Bruno", "Caio"]


def test_empatado_nao_vota_em_si_mesmo_no_desempate(api, cer, empate):
    d = api.get("/cedula", headers=empate["Bruno"]).json()["desempate"]
    assert [i["nome"] for i in d["indicados"]] == ["Caio"]
    bruno = cer.cats["Melhor meme"]["Bruno"]
    r = api.put(
        "/cedula/desempate", json={"indicado_id": bruno}, headers=empate["Bruno"]
    )
    assert r.status_code == 422


def test_voto_no_desempate_pela_cedula(api, cer, empate):
    caio = cer.cats["Melhor meme"]["Caio"]
    r = api.put("/cedula/desempate", json={"indicado_id": caio}, headers=empate["Ana"])
    assert r.status_code == 200
    assert api.get("/cedula", headers=empate["Ana"]).json()["desempate"]["voto"] == caio
    assert cer.controle()["votos_desempate"] == 1
    cer.avancar()
    assert [v["nome"] for v in cer.telao()["vencedores"]] == ["Caio"]
    r = api.put("/cedula/desempate", json={"indicado_id": caio}, headers=empate["Ana"])
    assert r.status_code == 409


def test_fechar_o_desempate_revela_o_vencedor(cer, empate):
    cer.desempatar({"Bruno": 10, "Caio": 7})
    cer.avancar()
    t = cer.telao()
    assert t["passo"] == "vencedor" and [v["nome"] for v in t["vencedores"]] == [
        "Bruno"
    ]


def test_desempate_empatado_divide_o_premio(api, cer, empate, db):
    cer.desempatar({"Bruno": 8, "Caio": 8})
    cer.avancar()
    assert [v["nome"] for v in cer.telao()["vencedores"]] == ["Bruno", "Caio"]
    [r] = api.get("/resultados").json()
    assert [v["nome"] for v in r["vencedores"]] == ["Bruno", "Caio"]


def test_reemitir_link_leva_o_voto_do_desempate(api, cer, empate, db):
    """Reemitido no meio do desempate, o amigo não ganha um segundo voto."""
    caio = cer.cats["Melhor meme"]["Caio"]
    api.put("/cedula/desempate", json={"indicado_id": caio}, headers=empate["Ana"])
    votante = next(
        v
        for v in api.get(f"/admin/edicoes/{cer.eid}").json()["votantes"]
        if v["nome"] == "Ana"
    )
    novo = api.post(f"/admin/votantes/{votante['id']}/reemitir").json()["token"]
    auth = {"Authorization": f"Bearer {novo}"}
    assert api.get("/cedula", headers=auth).json()["desempate"]["voto"] == caio
    api.put("/cedula/desempate", json={"indicado_id": caio}, headers=auth)
    assert cer.controle()["votos_desempate"] == 1
