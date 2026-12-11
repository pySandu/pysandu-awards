"""top 3 por votante e ordem das categorias

Revision ID: a1f3c9d2e7b4
Revises: 63ff75d1885d
Create Date: 2026-12-11 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1f3c9d2e7b4"
down_revision: str | Sequence[str] | None = "63ff75d1885d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "categoria",
        sa.Column("ordem", sa.Integer(), server_default="0", nullable=False),
    )
    # Mantém a ordem de criação nas edições que já existem.
    op.execute("UPDATE categoria SET ordem = id")
    # Votos já gravados viram 1º lugar.
    op.add_column(
        "voto",
        sa.Column("posicao", sa.SmallInteger(), server_default="1", nullable=False),
    )
    op.create_check_constraint("voto_posicao", "voto", "posicao BETWEEN 1 AND 3")
    op.drop_constraint("voto_token_hash_categoria_id_key", "voto", type_="unique")
    op.create_unique_constraint(
        "voto_token_hash_categoria_id_posicao_key",
        "voto",
        ["token_hash", "categoria_id", "posicao"],
    )
    op.create_unique_constraint(
        "voto_token_hash_categoria_id_indicado_id_key",
        "voto",
        ["token_hash", "categoria_id", "indicado_id"],
    )


def downgrade() -> None:
    # Sem o top 3, só o 1º lugar continua sendo um voto.
    op.execute("DELETE FROM voto WHERE posicao > 1")
    op.drop_constraint(
        "voto_token_hash_categoria_id_indicado_id_key", "voto", type_="unique"
    )
    op.drop_constraint(
        "voto_token_hash_categoria_id_posicao_key", "voto", type_="unique"
    )
    op.create_unique_constraint(
        "voto_token_hash_categoria_id_key", "voto", ["token_hash", "categoria_id"]
    )
    op.drop_constraint("voto_posicao", "voto", type_="check")
    op.drop_column("voto", "posicao")
    op.drop_column("categoria", "ordem")
