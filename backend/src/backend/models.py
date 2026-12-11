from datetime import datetime

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Edicao(Base):
    __tablename__ = "edicao"

    id: Mapped[int] = mapped_column(primary_key=True)
    ano: Mapped[int] = mapped_column(unique=True)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Onde a revelação ao vivo está: o telão mostra este passo desta categoria (R1).
    revelando_id: Mapped[int | None] = mapped_column(
        ForeignKey("categoria.id", use_alter=True, name="edicao_revelando_id_fkey")
    )
    passo: Mapped[str | None] = mapped_column(String(12))

    __table_args__ = (
        CheckConstraint(
            "passo IN ('categoria', 'indicados', 'empate', 'vencedor')",
            name="edicao_passo",
        ),
    )

    categorias: Mapped[list[Categoria]] = relationship(
        back_populates="edicao", foreign_keys="Categoria.edicao_id"
    )


class Pessoa(Base):
    """Cadastro único da pessoa, reutilizado em todas as edições (R17)."""

    __tablename__ = "pessoa"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))

    indicacoes: Mapped[list[Indicado]] = relationship(back_populates="pessoa")


ESTADOS_CATEGORIA = ("nao_aberta", "aberta", "fechada")


class Categoria(Base):
    __tablename__ = "categoria"
    __table_args__ = (
        UniqueConstraint("edicao_id", "nome"),
        CheckConstraint(
            "estado IN ('nao_aberta', 'aberta', 'fechada')", name="categoria_estado"
        ),
        CheckConstraint("NOT (grupo AND texto_livre)", name="categoria_um_tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    edicao_id: Mapped[int] = mapped_column(ForeignKey("edicao.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    # Texto livre: o amigo escreve a resposta e o host escolhe o(s) vencedor(es).
    texto_livre: Mapped[bool] = mapped_column(server_default=false())
    # Aberta a todo o grupo: os votantes da edição viram os indicados, mantidos em
    # sincronia pela API ao entrar ou sair votante.
    grupo: Mapped[bool] = mapped_column(server_default=false())
    # Só a categoria aberta recebe votos (R10).
    estado: Mapped[str] = mapped_column(String(12), server_default="nao_aberta")
    # Criada com a edição e apurada pelas vitórias, nunca votada (R13).
    ballon_dor: Mapped[bool] = mapped_column(server_default=false())
    # Ordem na cédula e na revelação, definida pelo host; o Ballon D'or fica por último.
    ordem: Mapped[int] = mapped_column(server_default="0")

    edicao: Mapped[Edicao] = relationship(
        back_populates="categorias", foreign_keys=[edicao_id]
    )
    indicados: Mapped[list[Indicado]] = relationship(back_populates="categoria")


class Indicado(Base):
    __tablename__ = "indicado"
    # Alvo da FK composta de voto/resultado: garante que o indicado é da categoria.
    __table_args__ = (UniqueConstraint("id", "categoria_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    # Nulo quando o indicado não é uma pessoa (ex.: "Churrasco de março").
    pessoa_id: Mapped[int | None] = mapped_column(ForeignKey("pessoa.id"), index=True)

    categoria: Mapped[Categoria] = relationship(back_populates="indicados")
    pessoa: Mapped[Pessoa | None] = relationship(back_populates="indicacoes")


class Votante(Base):
    __tablename__ = "votante"
    __table_args__ = (UniqueConstraint("pessoa_id", "edicao_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pessoa_id: Mapped[int] = mapped_column(ForeignKey("pessoa.id"))
    edicao_id: Mapped[int] = mapped_column(ForeignKey("edicao.id"), index=True)
    # SHA-256 hex do token do link; o token em texto puro nunca é gravado.
    # Nulo até o host gerar os links da edição.
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)

    pessoa: Mapped[Pessoa] = relationship()
    edicao: Mapped[Edicao] = relationship()


class Voto(Base):
    """Sem FK para votante: o voto não aponta para o nome de quem votou."""

    __tablename__ = "voto"
    __table_args__ = (
        # Uma linha por posição do top 3; texto livre usa só a posição 1.
        UniqueConstraint("token_hash", "categoria_id", "posicao"),
        UniqueConstraint("token_hash", "categoria_id", "indicado_id"),
        ForeignKeyConstraint(
            ["indicado_id", "categoria_id"], ["indicado.id", "indicado.categoria_id"]
        ),
        CheckConstraint(
            "(indicado_id IS NULL) <> (texto IS NULL)", name="voto_indicado_ou_texto"
        ),
        CheckConstraint("posicao BETWEEN 1 AND 3", name="voto_posicao"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nulo após anonimização (R18); NULLs não colidem na restrição de unicidade.
    token_hash: Mapped[str | None] = mapped_column(String(64))
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"), index=True)
    # Exatamente um dos dois: indicado escolhido ou resposta em texto livre.
    # O tipo (indicado ou texto) conforme categoria.texto_livre é validado pela API de voto.
    indicado_id: Mapped[int | None]
    texto: Mapped[str | None] = mapped_column(String(280))
    # 1º, 2º ou 3º lugar no top 3 de quem votou: vale 3, 2 ou 1 ponto.
    posicao: Mapped[int] = mapped_column(SmallInteger, server_default="1")


class Resultado(Base):
    """Uma linha por vencedor; empate não resolvido grava mais de uma (R3).

    Em texto livre o host pode marcar mais de uma resposta vencedora.
    """

    __tablename__ = "resultado"
    __table_args__ = (
        UniqueConstraint("categoria_id", "indicado_id"),
        ForeignKeyConstraint(
            ["indicado_id", "categoria_id"], ["indicado.id", "indicado.categoria_id"]
        ),
        CheckConstraint(
            "(indicado_id IS NULL) <> (texto IS NULL)",
            name="resultado_indicado_ou_texto",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"), index=True)
    indicado_id: Mapped[int | None]
    # Resposta vencedora escolhida pelo host numa categoria de texto livre.
    texto: Mapped[str | None] = mapped_column(String(280))
    # Pontos do top 3 (vitórias no Ballon D'or); nulo quando o host escolhe o vencedor.
    votos: Mapped[int | None]
    revelado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Desempate(Base):
    __tablename__ = "desempate"

    id: Mapped[int] = mapped_column(primary_key=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"), unique=True)
    aberto_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    fechado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Indicados empatados na apuração; só eles concorrem no desempate (R3).
    empatados: Mapped[list[int]] = mapped_column(ARRAY(Integer))


class VotoDesempate(Base):
    """Voto relâmpago; separado de voto, que já guarda o voto original na categoria."""

    __tablename__ = "voto_desempate"
    __table_args__ = (UniqueConstraint("desempate_id", "token_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    desempate_id: Mapped[int] = mapped_column(ForeignKey("desempate.id"), index=True)
    # Nulo após anonimização (R18), como em voto.
    token_hash: Mapped[str | None] = mapped_column(String(64))
    indicado_id: Mapped[int] = mapped_column(ForeignKey("indicado.id"))
