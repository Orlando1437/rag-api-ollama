from typing import Any

from fastapi import Query

from app.core.config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT

# Mayor entero de una columna "integer" de PostgreSQL: por encima la base da error.
MAX_ENTERO = 2**31 - 1


class PaginationParams:
    def __init__(
        self,
        limit: int = Query(
            DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT, description="Cantidad máxima de registros"
        ),
        offset: int = Query(0, ge=0, le=MAX_ENTERO, description="Desplazamiento para paginación"),
    ):
        self.limit = limit
        self.offset = offset


def paginated_result(items: list[Any], total: int, limit: int, offset: int) -> dict:
    return {"items": items, "total": total, "limit": limit, "offset": offset}
