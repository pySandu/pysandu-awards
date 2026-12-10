import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from backend.db import engine
from backend.models import Categoria, Edicao, Indicado, Pessoa, Resultado, Votante, Voto


def test_migracoes_criam_o_schema(migrated):
    tabelas = set(inspect(engine()).get_table_names())
    assert {
        "edicao",
        "pessoa",
        "categoria",
        "indicado",
        "votante",
        "voto",
        "resultado",
        "desempate",
    } <= tabelas


def test_nenhuma_coluna_guarda_token_em_texto_puro(migrated):
    insp = inspect(engine())
    colunas = {c["name"] for t in ("votante", "voto") for c in insp.get_columns(t)}
    assert "token" not in colunas
    assert "votante_id" not in {c["name"] for c in insp.get_columns("voto")}


def _edicoes(db):
    e26, e27 = Edicao(ano=2026), Edicao(ano=2027)
    db.add_all([e26, e27])
    db.flush()
    return e26, e27


def test_edicoes_nao_se_misturam(db):
    e26, e27 = _edicoes(db)
    meme26 = Categoria(edicao=e26, nome="Melhor meme")
    meme27 = Categoria(edicao=e27, nome="Melhor meme")
    meme26.indicados.append(Indicado(nome="Bruno"))
    meme27.indicados.append(Indicado(nome="Caio"))
    db.add_all([meme26, meme27])
    db.flush()
    db.add_all(
        [
            Voto(
                token_hash="a" * 64,
                categoria_id=meme26.id,
                indicado_id=meme26.indicados[0].id,
            ),
            Voto(
                token_hash="b" * 64,
                categoria_id=meme27.id,
                indicado_id=meme27.indicados[0].id,
            ),
        ]
    )
    db.flush()

    cats = db.scalars(select(Categoria).where(Categoria.edicao_id == e27.id)).all()
    assert [c.id for c in cats] == [meme27.id]
    assert [i.nome for i in cats[0].indicados] == ["Caio"]
    votos = db.scalars(select(Voto).where(Voto.categoria_id == meme27.id)).all()
    assert [v.token_hash for v in votos] == ["b" * 64]


def test_pessoa_indicada_em_dois_anos(db):
    e26, e27 = _edicoes(db)
    ana = Pessoa(nome="Ana")
    db.add_all(
        [
            Categoria(
                edicao=e26,
                nome="Melhor meme",
                indicados=[Indicado(nome="Ana", pessoa=ana)],
            ),
            Categoria(
                edicao=e27,
                nome="Melhor meme",
                indicados=[Indicado(nome="Ana", pessoa=ana)],
            ),
        ]
    )
    db.flush()

    assert db.scalars(select(Pessoa).where(Pessoa.nome == "Ana")).all() == [ana]
    assert {i.categoria.edicao.ano for i in ana.indicacoes} == {2026, 2027}


def test_indicado_sem_pessoa(db):
    e26, _ = _edicoes(db)
    churras = Indicado(nome="Churrasco de março")
    db.add(Categoria(edicao=e26, nome="Rolê do ano", indicados=[churras]))
    db.flush()
    assert churras.pessoa_id is None


def test_um_voto_por_token_por_categoria(db):
    e26, _ = _edicoes(db)
    cat = Categoria(edicao=e26, nome="Melhor meme", indicados=[Indicado(nome="Bruno")])
    db.add(cat)
    db.flush()
    ind = cat.indicados[0].id
    db.add(Voto(token_hash="a" * 64, categoria_id=cat.id, indicado_id=ind))
    db.flush()
    db.add(Voto(token_hash="a" * 64, categoria_id=cat.id, indicado_id=ind))
    with pytest.raises(IntegrityError):
        db.flush()


def test_votos_anonimizados_nao_colidem(db):
    e26, _ = _edicoes(db)
    cat = Categoria(edicao=e26, nome="Melhor meme", indicados=[Indicado(nome="Bruno")])
    db.add(cat)
    db.flush()
    ind = cat.indicados[0].id
    db.add_all(
        [Voto(token_hash=None, categoria_id=cat.id, indicado_id=ind) for _ in range(2)]
    )
    db.flush()


def test_voto_em_indicado_de_outra_categoria_e_recusado(db):
    e26, _ = _edicoes(db)
    a = Categoria(edicao=e26, nome="A", indicados=[Indicado(nome="Bruno")])
    b = Categoria(edicao=e26, nome="B")
    db.add_all([a, b])
    db.flush()
    db.add(Voto(token_hash="a" * 64, categoria_id=b.id, indicado_id=a.indicados[0].id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_votante_unico_por_edicao(db):
    e26, _ = _edicoes(db)
    ana = Pessoa(nome="Ana")
    db.add(ana)
    db.flush()
    db.add_all(
        [
            Votante(pessoa_id=ana.id, edicao_id=e26.id, token_hash="a" * 64),
            Votante(pessoa_id=ana.id, edicao_id=e26.id, token_hash="b" * 64),
        ]
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_categoria_de_texto_livre(db):
    e26, _ = _edicoes(db)
    frase = Categoria(edicao=e26, nome="Frase do ano", texto_livre=True)
    db.add(frase)
    db.flush()
    db.add_all(
        [
            Voto(token_hash="a" * 64, categoria_id=frase.id, texto="Bora que bora"),
            Voto(token_hash="b" * 64, categoria_id=frase.id, texto="Já tô chegando"),
        ]
    )
    db.flush()
    # O host escolhe duas respostas vencedoras, sem contagem de votos.
    db.add_all(
        [
            Resultado(categoria_id=frase.id, texto="Bora que bora"),
            Resultado(categoria_id=frase.id, texto="Já tô chegando"),
        ]
    )
    db.flush()


def test_categoria_comum_por_padrao(db):
    e26, _ = _edicoes(db)
    cat = Categoria(edicao=e26, nome="Melhor meme")
    db.add(cat)
    db.flush()
    db.refresh(cat)
    assert cat.texto_livre is False


@pytest.mark.parametrize("modelo", [Voto, Resultado])
@pytest.mark.parametrize("com_indicado,texto", [(True, "e os dois?"), (False, None)])
def test_exige_indicado_ou_texto(db, modelo, com_indicado, texto):
    e26, _ = _edicoes(db)
    cat = Categoria(edicao=e26, nome="Melhor meme", indicados=[Indicado(nome="Bruno")])
    db.add(cat)
    db.flush()
    db.add(
        modelo(
            categoria_id=cat.id,
            indicado_id=cat.indicados[0].id if com_indicado else None,
            texto=texto,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
