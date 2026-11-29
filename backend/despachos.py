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


def validar_lineas_despacho(con, lineas):
    errores = []

    if not isinstance(lineas, list) or not lineas:
        errores.append(
            "El despacho debe contener al menos un producto."
        )
        return errores

    productos_vistos = set()

    for linea in lineas:
        producto_id = str(
            linea.get("producto_id", "")
        ).strip()

        cantidad = linea.get("cantidad")

        if not producto_id:
            errores.append(
                "Hay una línea sin producto."
            )
            continue

        if producto_id in productos_vistos:
            errores.append(
                f"El producto {producto_id} está repetido."
            )
            continue

        productos_vistos.add(producto_id)

        try:
            cantidad = int(cantidad)
        except (TypeError, ValueError):
            errores.append(
                f"La cantidad de {producto_id} no es válida."
            )
            continue

        if cantidad <= 0:
            errores.append(
                f"La cantidad de {producto_id} debe ser mayor que cero."
            )
            continue

        producto = con.execute(
            """
            SELECT *
            FROM productos
            WHERE id = ?
            """,
            (producto_id,)
        ).fetchone()

        if producto is None:
            errores.append(
                f"El producto {producto_id} no existe."
            )
            continue

        disponible = calcular_disponible(
            producto
        )

        if cantidad > disponible:
            errores.append(
                f"Stock disponible insuficiente para {producto_id}. "
                f"Disponible: {disponible}."
            )

    return errores


def reservar_stock_despacho(con, lineas):
    for linea in lineas:
        producto_id = str(
            linea["producto_id"]
        ).strip()

        cantidad = int(
            linea["cantidad"]
        )

        resultado = con.execute(
            """
            UPDATE productos
            SET stock_reservado =
                stock_reservado + ?
            WHERE id = ?
              AND (
                    stock_actual -
                    stock_reservado
                  ) >= ?
            """,
            (
                cantidad,
                producto_id,
                cantidad
            )
        )

        if resultado.rowcount != 1:
            raise RuntimeError(
                f"No se pudo reservar stock para "
                f"{producto_id}."
            )

def registrar_despacho(con, datos, lineas, usuario_id, ahora=None):
    
