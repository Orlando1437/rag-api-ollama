from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import EMBEDDING_DIMENSIONES
from app.core.database import Base
from app.models.documento import Documento


class Fragmento(Base):
    """Pedazo de un documento con su embedding (vector que representa su significado)."""

    __tablename__ = "fragmentos"
    __table_args__ = (
        UniqueConstraint("id_documento", "orden"),
        # Índice HNSW: búsqueda rápida de los vectores más cercanos por distancia coseno.
        Index(
            "ix_fragmentos_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    id_documento: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    orden: Mapped[int]  # posición dentro del documento (0, 1, 2...)
    texto: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONES))

    documento: Mapped[Documento] = relationship(back_populates="fragmentos")
