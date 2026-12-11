import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import admin, auth, votacao

app = FastAPI(title="pySandu Awards")
app.add_middleware(
    CORSMiddleware,
    # Tolera espaços e "/" final, erros comuns ao colar a URL no painel do Render.
    allow_origins=[
        o.strip().rstrip("/")
        for o in os.environ.get("CORS_ORIGINS", "").split(",")
        if o.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(votacao.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
