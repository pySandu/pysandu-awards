from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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

    categorias: Mapped[list[Categoria]] = relationship(back_populates="edicao")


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

    edicao: Mapped[Edicao] = relationship(back_populates="categorias")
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


class Voto(Base):
    """Sem FK para votante: o voto não aponta para o nome de quem votou."""

    __tablename__ = "voto"
    __table_args__ = (
        UniqueConstraint("token_hash", "categoria_id"),
        ForeignKeyConstraint(
            ["indicado_id", "categoria_id"], ["indicado.id", "indicado.categoria_id"]
        ),
        CheckConstraint(
            "(indicado_id IS NULL) <> (texto IS NULL)", name="voto_indicado_ou_texto"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nulo após anonimização (R18); NULLs não colidem na restrição de unicidade.
    token_hash: Mapped[str | None] = mapped_column(String(64))
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categoria.id"), index=True)
    # Exatamente um dos dois: indicado escolhido ou resposta em texto livre.
    # O tipo (indicado ou texto) conforme categoria.texto_livre é validado pela API de voto.
    indicado_id: Mapped[int | None]
    texto: Mapped[str | None] = mapped_column(String(280))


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
    # Nulo quando o vencedor é escolhido pelo host, sem contagem.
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
