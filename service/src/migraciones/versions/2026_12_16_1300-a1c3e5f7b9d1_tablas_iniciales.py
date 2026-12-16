"""tablas iniciales: documentos y fragmentos con pgvector

Revision ID: a1c3e5f7b9d1
Revises:
Create Date: 2026-12-16 13:00:00.000000-05:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


# revision identifiers, used by Alembic.
revision: str = 'a1c3e5f7b9d1'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Extensión de PostgreSQL que agrega el tipo "vector" y la búsqueda por similitud.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table('documentos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nombre', sa.String(length=255), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('tamano_bytes', sa.Integer(), nullable=False),
    sa.Column('hash_sha256', sa.String(length=64), nullable=False),
    sa.Column('total_fragmentos', sa.Integer(), nullable=False),
    sa.Column('estado', sa.String(length=10), server_default='ACTIVO', nullable=False),
    sa.Column('fecha_registro', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("estado IN ('ACTIVO', 'ANULADO')", name=op.f('ck_documentos_estado')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_documentos')),
    sa.UniqueConstraint('hash_sha256', name=op.f('uq_documentos_hash_sha256'))
    )
    op.create_table('fragmentos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('id_documento', sa.Integer(), nullable=False),
    sa.Column('orden', sa.Integer(), nullable=False),
    sa.Column('texto', sa.Text(), nullable=False),
    sa.Column('embedding', Vector(dim=768), nullable=False),
    sa.ForeignKeyConstraint(['id_documento'], ['documentos.id'], name=op.f('fk_fragmentos_id_documento')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fragmentos')),
    sa.UniqueConstraint('id_documento', 'orden', name=op.f('uq_fragmentos_id_documento_orden'))
    )
    op.create_index(op.f('ix_fragmentos_id_documento'), 'fragmentos', ['id_documento'], unique=False)

    # Índice HNSW: búsqueda aproximada de vecinos cercanos por distancia coseno.
    # Sin él, cada pregunta compararía el vector contra todos los fragmentos.
    op.create_index(
        'ix_fragmentos_embedding_hnsw', 'fragmentos', ['embedding'], unique=False,
        postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'},
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_fragmentos_embedding_hnsw', table_name='fragmentos')
    op.drop_index(op.f('ix_fragmentos_id_documento'), table_name='fragmentos')
    op.drop_table('fragmentos')
    op.drop_table('documentos')
