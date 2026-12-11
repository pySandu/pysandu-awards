"""Estado e ajudas compartilhados pelos steps BDD; tudo passa pela API HTTP."""

import itertools
import re
from pathlib import Path

from sqlalchemy import func, select

from backend.models import Desempate, Indicado, Voto, VotoDesempate

FEATURES = Path(__file__).parents[3] / "docs/features"
_hash = (f"{n:064x}" for n in itertools.count(10**6))


def feature(nome: str) -> str:
    return str(FEATURES / nome)


def nomes(texto: str) -> list[str]:
    """Extrai os nomes entre aspas de '"Ana", "Bruno" e "Caio"'."""
    return re.findall(r'"([^"]+)"', texto)


class Mundo:
    def __init__(self, api, db):
        self.api, self.db = api, db
        self.eids: dict[int, int] = {}
        self.pessoas: dict[str, int] = {}
        self.cats: dict[tuple[int, str], dict] = {}
        self.tokens: dict[str, str] = {}

    # --- cadastro ---------------------------------------------------------

    def edicao(self, ano: int = 2026) -> int:
        if ano not in self.eids:
            r = self.api.post("/admin/edicoes", json={"ano": ano})
            assert r.status_code == 201, r.text
            self.eids[ano] = r.json()["id"]
        return self.eids[ano]

    @property
    def eid(self) -> int:
        return self.edicao(2026)

    def pessoa(self, nome: str) -> int:
        if nome not in self.pessoas:
            r = self.api.post("/admin/pessoas", json={"nome": nome})
            self.pessoas[nome] = r.json()["id"]
        return self.pessoas[nome]

    def votante(self, nome: str, ano: int = 2026) -> str:
        """Cadastra o amigo como votante, gera o link e devolve o token."""
        if nome not in self.tokens:
            r = self.api.post(
                f"/admin/edicoes/{self.edicao(ano)}/votantes",
                json={"pessoa_id": self.pessoa(nome)},
            )
            assert r.status_code in (201, 409), r.text
            self.gerar_links(ano)
        return self.tokens[nome]

    def gerar_links(self, ano: int = 2026) -> list[dict]:
        links = self.api.post(f"/admin/edicoes/{self.edicao(ano)}/links").json()
        self.tokens.update({link["nome"]: link["token"] for link in links})
        return links

    def headers(self, nome: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.tokens[nome]}"}

    def categoria(
        self,
        nome: str,
        indicados=(),
        avulsos=(),
        votos: dict[str, int] | None = None,
        estado: str = "fechada",
        ano: int = 2026,
        **tipo,
    ) -> int:
        """votos: {"Bruno": 3}; cada chave vira indicado (pessoa, ou avulso se listado)."""
        votos = votos or {}
        pessoas = [*indicados, *(n for n in votos if n not in avulsos)]
        corpo = {
            "nome": nome,
            "indicados": [
                *({"pessoa_id": self.pessoa(n)} for n in dict.fromkeys(pessoas)),
                *({"nome": n} for n in dict.fromkeys([*avulsos])),
            ],
            **tipo,
        }
        if tipo.get("grupo"):
            corpo["indicados"] = []
        r = self.api.post(f"/admin/edicoes/{self.edicao(ano)}/categorias", json=corpo)
        assert r.status_code == 201, r.text
        c = r.json()
        ids = {i["nome"]: i["id"] for i in c["indicados"]}
        self.cats[(ano, nome)] = {"id": c["id"], "indicados": ids}
        self.estado(nome, estado, ano)
        for n, k in votos.items():
            self.votos(c["id"], k, indicado_id=ids[n])
        return c["id"]

    def cat(self, nome: str, ano: int = 2026) -> dict:
        return self.cats[(ano, nome)]

    def estado(self, nome: str, estado: str, ano: int = 2026):
        r = self.api.patch(
            f"/admin/categorias/{self.cat(nome, ano)['id']}", json={"estado": estado}
        )
        assert r.status_code == 200, r.text

    def detalhe(self, ano: int = 2026) -> dict:
        return self.api.get(f"/admin/edicoes/{self.edicao(ano)}").json()

    # --- votos ------------------------------------------------------------

    def votos(self, categoria_id: int, k: int, **valor):
        """Votos direto no banco, cada um com seu hash de token."""
        self.db.add_all(
            Voto(token_hash=next(_hash), categoria_id=categoria_id, **valor)
            for _ in range(k)
        )
        self.db.flush()

    def votar(self, nome, cat, alvo, ano: int = 2026, headers=None):
        """alvo em 1º; completa o top 3 com os outros indicados, menos o próprio."""
        c = self.cat(cat, ano)
        outros = [i for n, i in c["indicados"].items() if n not in (alvo, nome)]
        return self.api.put(
            f"/cedula/votos/{c['id']}",
            json={"indicados": [c["indicados"][alvo], *outros][:3]},
            headers=headers or self.headers(nome),
        )

    def total_votos(self) -> int:
        return self.db.scalar(select(func.count()).select_from(Voto))

    def cedula(self, nome: str | None = None, headers=None):
        return self.api.get("/cedula", headers=headers or self.headers(nome))

    def opcoes(self, nome: str, cat: str) -> list[str]:
        cedula = self.cedula(nome).json()
        [c] = [c for c in cedula["categorias"] if c["nome"] == cat]
        return [i["nome"] for i in c["indicados"]]

    # --- cerimônia --------------------------------------------------------

    def controle(self) -> dict:
        return self.api.get(f"/admin/edicoes/{self.eid}/revelacao").json()

    def avancar(self, **body):
        c = self.controle()
        return self.api.post(
            f"/admin/edicoes/{self.eid}/revelacao/avancar",
            json={"revelando_id": c["revelando_id"], "passo": c["passo"], **body},
        )

    def iniciar(self, nome: str):
        return self.api.post(
            f"/admin/edicoes/{self.eid}/revelacao/iniciar",
            json={"categoria_id": self.cat(nome)["id"]},
        )

    def telao(self) -> dict:
        return self.api.get("/ao-vivo").json()

    def revelar(self, nome: str):
        """Leva a categoria até o vencedor (ou até o empate)."""
        assert self.iniciar(nome).status_code == 200
        while self.controle()["passo"] not in ("vencedor", "empate"):
            assert self.avancar().status_code == 200

    def revelar_ballon(self) -> dict:
        """Os três passos do Ballon D'or; devolve o telão (vencedor ou empate)."""
        for _ in range(3):
            assert self.avancar().status_code == 200
        return self.telao()

    def desempatar(self, votos: dict[str, int]):
        """Votos relâmpago direto no banco: {"Bruno": 10, ...}."""
        t = self.telao()
        cid = (
            self.controle()["ballon_id"]
            if t["ballon_dor"]
            else self.cat(t["categoria"])["id"]
        )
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
