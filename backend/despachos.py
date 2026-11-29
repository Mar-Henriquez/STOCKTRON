# Lógica de despachos
from datetime import datetime


def siguiente_folio_despacho(con, ahora=None):
    if ahora is None:
        ahora = datetime.now()

    prefijo = f"DP-{ahora.year}-"

    fila = con.execute(
        """
        SELECT MAX(
            CAST(
                substr(folio, 9)
                AS INTEGER
            )
        )
        FROM despachos
        WHERE folio LIKE ?
        """,
        (prefijo + "%",)
    ).fetchone()

    consecutivo = (fila[0] or 0) + 1

    return f"{prefijo}{consecutivo:03d}"


def calcular_disponible(producto):
    stock_actual = int(
        producto["stock_actual"] or 0
    )

    stock_reservado = int(
        producto["stock_reservado"] or 0
    )

    return max(
        stock_actual - stock_reservado,
        0
    )
  
