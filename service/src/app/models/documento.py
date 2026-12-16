from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:  # solo para el tipo; evita la importación circular con fragmento.py
    from app.models.fragmento import Fragmento

ESTADOS_DOCUMENTO = ("ACTIVO", "ANULADO")


class Documento(Base):
    """Archivo cargado. Nada se borra: un documento ANULADO deja de usarse en las búsquedas."""

    __tablename__ = "documentos"
    __table_args__ = (CheckConstraint("estado IN ('ACTIVO', 'ANULADO')", name="estado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(255))
    tipo: Mapped[str] = mapped_column(String(10))  # txt, md o pdf
    tamano_bytes: Mapped[int]
    # Huella del contenido: evita cargar dos veces el mismo archivo.
    hash_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    total_fragmentos: Mapped[int] = mapped_column(default=0)
    estado: Mapped[str] = mapped_column(String(10), default="ACTIVO", server_default="ACTIVO")
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    fragmentos: Mapped[list["Fragmento"]] = relationship(
        back_populates="documento", order_by="Fragmento.orden"
    )
