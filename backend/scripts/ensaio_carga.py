"""Ensaio de carga da cerimônia (#20, d9 › Ensaio de carga antes da cerimônia).

Simula a noite: N amigos abrem a cédula, votam e ficam com a página aberta (ela confere
o desempate a cada 5 s), dois telões seguem /ao-vivo/eventos e o Live Control atualiza
a cada 2 s. Cria uma edição descartável (ano 2000, que não é a "ao vivo" se houver
edição mais nova) e imprime os ids para a limpeza.

    ADMIN_PASSWORD=... uv run python scripts/ensaio_carga.py --api https://... --site https://...
"""

import argparse
import asyncio
import os
import statistics
import time
from collections import Counter

import httpx

ANO = 2000
latencias: list[float] = []
falhas: Counter[str] = Counter()


async def chamar(
    c: httpx.AsyncClient, metodo: str, url: str, **kw
) -> httpx.Response | None:
    inicio = time.perf_counter()
    try:
        r = await c.request(metodo, url, **kw)
    except httpx.HTTPError as e:
        falhas[f"{metodo} {_rota(url)}: {type(e).__name__}"] += 1
        return None
    latencias.append(time.perf_counter() - inicio)
    if r.status_code >= 400:
        falhas[f"{metodo} {_rota(url)}: HTTP {r.status_code}"] += 1
    return r


def _rota(url: str) -> str:
    # Agrupa /cedula/votos/123 e afins numa rota só, para o relatório.
    return "/".join("{id}" if p.isdigit() else p for p in url.split("/"))


async def amigo(api: str, site: str, token: str, ate: float) -> None:
    h = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(base_url=api, timeout=30) as c:
        await chamar(c, "GET", f"{site}/live")  # página estática da Vercel
        r = await chamar(c, "GET", "/cedula", headers=h)
        if r is None or r.status_code != 200:
            return
        for cat in r.json()["categorias"]:
            await asyncio.sleep(1)  # tempo de escolher
            await chamar(
                c,
                "PUT",
                f"/cedula/votos/{cat['id']}",
                headers=h,
                json={"indicados": [i["id"] for i in cat["indicados"][:3]]}
                if not cat["texto_livre"]
                else {"texto": "Ensaio"},
            )
        while time.monotonic() < ate:
            await asyncio.sleep(5)
            await chamar(c, "GET", "/cedula", headers=h)


async def telao(api: str, ate: float) -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(30, read=None)) as c:
        try:
            async with c.stream("GET", f"{api}/ao-vivo/eventos") as r:
                if r.status_code != 200:
                    falhas[f"SSE: HTTP {r.status_code}"] += 1
                    return
                async for linha in r.aiter_lines():
                    if linha.startswith("data:"):
                        latencias.append(0.0)  # evento recebido
                    if time.monotonic() >= ate:
                        return
        except httpx.HTTPError as e:
            falhas[f"SSE: {type(e).__name__}"] += 1


async def live_control(c: httpx.AsyncClient, eid: int, ate: float) -> None:
    while time.monotonic() < ate:
        await chamar(c, "GET", f"/admin/edicoes/{eid}/revelacao")
        await asyncio.sleep(2)


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--api", required=True)
    p.add_argument("--site", required=True)
    p.add_argument("--amigos", type=int, default=30)
    p.add_argument("--segundos", type=int, default=90)
    a = p.parse_args()
    senha = os.environ["ADMIN_PASSWORD"]

    async with httpx.AsyncClient(base_url=a.api, timeout=90) as adm:
        (await adm.get("/health")).raise_for_status()  # acorda o Render
        token = (
            (await adm.post("/admin/login", json={"senha": senha}))
            .raise_for_status()
            .json()["token"]
        )
        adm.headers["Authorization"] = f"Bearer {token}"
        r = await adm.post("/admin/edicoes", json={"ano": ANO})
        if r.status_code != 201:
            raise SystemExit(f"Não criou a edição {ANO}: {r.status_code} {r.text}")
        eid = r.json()["id"]
        print(f"edição de ensaio: id={eid} ano={ANO}", flush=True)
        pessoas = []
        for n in range(a.amigos):
            pid = (
                await adm.post("/admin/pessoas", json={"nome": f"Ensaio {n + 1:02}"})
            ).json()["id"]
            pessoas.append(pid)
            await adm.post(f"/admin/edicoes/{eid}/votantes", json={"pessoa_id": pid})
        print(f"pessoas de ensaio: ids={pessoas[0]}..{pessoas[-1]}", flush=True)
        for nome in ("Ensaio A", "Ensaio B", "Ensaio C"):
            cat = (
                (
                    await adm.post(
                        f"/admin/edicoes/{eid}/categorias",
                        json={"nome": nome, "grupo": True, "indicados": []},
                    )
                )
                .raise_for_status()
                .json()
            )
            await adm.patch(f"/admin/categorias/{cat['id']}", json={"estado": "aberta"})
        links = (
            (await adm.post(f"/admin/edicoes/{eid}/links")).raise_for_status().json()
        )

        latencias.clear()
        inicio = time.monotonic()
        ate = inicio + a.segundos
        await asyncio.gather(
            *(amigo(a.api, a.site, link["token"], ate) for link in links),
            telao(a.api, ate),
            telao(a.api, ate),
            live_control(adm, eid, ate),
        )
        await adm.post(f"/admin/edicoes/{eid}/encerrar")

    reais = sorted(x for x in latencias if x > 0)
    print(f"\n{a.amigos} amigos + 2 telões + Live Control por {a.segundos} s")
    print(
        f"requisições: {len(reais)}  eventos SSE: {latencias.count(0.0)}  falhas: {sum(falhas.values())}"
    )
    if reais:
        p95 = reais[int(len(reais) * 0.95) - 1]
        print(
            f"latência: mediana {statistics.median(reais) * 1000:.0f} ms  p95 {p95 * 1000:.0f} ms  máx {reais[-1] * 1000:.0f} ms"
        )
    for k, v in falhas.most_common():
        print(f"  {v}× {k}")
    raise SystemExit(1 if falhas else 0)


if __name__ == "__main__":
    asyncio.run(main())
