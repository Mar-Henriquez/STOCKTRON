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
    if ahora is None:
        ahora = datetime.now()

    errores_datos = []

    origen = str(
        datos.get(
            "origen",
            ""
        )
    ).strip()

    cliente = str(
        datos.get(
            "cliente",
            ""
        )
    ).strip()

    metodo_entrega = str(
        datos.get(
            "metodo_entrega",
            ""
        )
    ).strip()

    fecha_entrega = str(
        datos.get(
            "fecha_entrega",
            ""
        )
    ).strip()

    if origen not in (
        "TD-01",
        "TD-02",
        "TD-03"
    ):
        errores_datos.append(
            "Debe indicar un origen de despacho válido."
        )

    if not cliente:
        errores_datos.append(
            "El cliente o razón social es obligatorio."
        )

    if metodo_entrega not in (
        "DOMICILIO",
        "TRANSPORTISTA",
        "RETIRO"
    ):
        errores_datos.append(
            "Debe indicar un método de entrega válido."
        )

    if not fecha_entrega:
        errores_datos.append(
            "La fecha programada de entrega es obligatoria."
        )

        if fecha_entrega:
        try:
            fecha_programada = datetime.strptime(
                fecha_entrega,
                "%Y-%m-%d"
            ).date()

            if fecha_programada < ahora.date():
                errores_datos.append(
                    "La fecha programada de entrega "
                    "no puede ser anterior a hoy."
                )

        except ValueError:
            errores_datos.append(
                "La fecha programada de entrega "
                "no tiene un formato válido."
            )

    telefono_contacto = str(
        datos.get(
            "telefono_contacto",
            ""
        )
    ).strip()

    if not telefono_contacto:
        errores_datos.append(
            "El teléfono de contacto es obligatorio."
        )

    if metodo_entrega != "RETIRO":
        campos_envio = {
            "transportista":
                "El transportista es obligatorio.",
            "destinatario":
                "El destinatario es obligatorio.",
            "provincia":
                "La provincia es obligatoria.",
            "municipio":
                "El municipio es obligatorio.",
            "sector":
                "El sector es obligatorio.",
            "direccion":
                "La calle y número son obligatorios."
        }

        for campo, mensaje in campos_envio.items():
            valor = str(
                datos.get(
                    campo,
                    ""
                )
            ).strip()

            if not valor:
                errores_datos.append(
                    mensaje
                )

    if errores_datos:
        return {
            "aprobado": False,
            "errores": errores_datos
        }

    errores = validar_lineas_despacho(
        con,
        lineas
    )

    if errores:
        return {
            "aprobado": False,
            "errores": errores
        }

    factura = str(
        datos.get(
            "factura",
            ""
        )
    ).strip()

    if (
        datos.get("origen") in (
            "TD-01",
            "TD-02"
        )
        and factura
    ):
        despacho_existente = con.execute(
            """
            SELECT folio
            FROM despachos
            WHERE factura = ?
              AND estado != 'Anulada'
            LIMIT 1
            """,
            (
                factura,
            )
        ).fetchone()

        if despacho_existente is not None:
            return {
                "aprobado": False,
                "errores": [
                    "La factura "
                    f"{factura} ya tiene el despacho "
                    f"{despacho_existente['folio']}."
                ]
            }

    folio = siguiente_folio_despacho(
        con,
        ahora
    )

    subtotal = 0.0
    itbis = 0.0
    total = 0.0

    for linea in lineas:
        cantidad = int(
            linea["cantidad"]
        )

        producto = con.execute(
            """
            SELECT *
            FROM productos
            WHERE id = ?
            """,
            (
                linea["producto_id"],
            )
        ).fetchone()

        tasa_itbis = float(
            producto["tasa_itbis"] or 0
        )

        precio_sin_itbis = float(
            linea["precio_sin_itbis"]
        )

        if precio_sin_itbis <= 0:
            return {
                "aprobado": False,
                "errores": [
                    "El precio unitario debe ser mayor que cero."
                ]
            }

        if datos.get("origen") == "TD-03":
            motivo_precio = str(
                linea.get(
                    "motivo_precio",
                    ""
                )
            ).strip()

            if not motivo_precio:
                return {
                    "aprobado": False,
                    "errores": [
                        "El despacho manual TD-03 requiere "
                        "un motivo para el precio impuesto."
                    ]
                }

            costo_referencia = float(
                producto["costo_referencia"] or 0
            )

            if (
                precio_sin_itbis <
                costo_referencia
            ):
                autorizador_id = str(
                    linea.get(
                        "autorizado_por",
                        ""
                    )
                ).strip()

                if not autorizador_id:
                    return {
                        "aprobado": False,
                        "errores": [
                            "El precio está por debajo del costo "
                            "de referencia y requiere autorización "
                            "de un Administrador."
                        ]
                    }

                autorizador = con.execute(
                    """
                    SELECT id, rol, estado
                    FROM usuarios
                    WHERE id = ?
                    """,
                    (
                        autorizador_id,
                    )
                ).fetchone()

                if (
                    autorizador is None
                    or autorizador["rol"] !=
                    "Administrador"
                    or autorizador["estado"] !=
                    "Activo"
                ):
                    return {
                        "aprobado": False,
                        "errores": [
                            "El usuario indicado no es un "
                            "Administrador activo."
                        ]
                    }

        itbis_unitario = (
            precio_sin_itbis *
            tasa_itbis
        )

        precio_con_itbis = (
            precio_sin_itbis +
            itbis_unitario
        )

        subtotal_linea = (
            precio_sin_itbis *
            cantidad
        )

        itbis_linea = (
            itbis_unitario *
            cantidad
        )

        total_linea = (
            precio_con_itbis *
            cantidad
        )

        linea["tasa_itbis"] = tasa_itbis
        linea["itbis_unitario"] = itbis_unitario
        linea["precio_con_itbis"] = precio_con_itbis
        linea["subtotal"] = subtotal_linea
        linea["itbis_linea"] = itbis_linea
        linea["total_linea"] = total_linea

        subtotal += subtotal_linea
        itbis += itbis_linea
        total += total_linea

    con.execute("BEGIN IMMEDIATE")

    try:
        con.execute(
            """
            INSERT INTO despachos
            (
                folio,
                origen,
                factura,
                tipo_comprobante,
                fecha_factura,
                cliente,
                identificacion_fiscal,
                telefono_cliente,
                documento_respaldo,
                metodo_entrega,
                fecha_entrega,
                transportista,
                destinatario,
                telefono_contacto,
                provincia,
                municipio,
                sector,
                direccion,
                referencia,
                numero_guia,
                observacion,
                subtotal,
                itbis,
                total,
                estado,
                fecha_hora,
                usuario_id
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?
            )
            """,
            (
                folio,
                datos.get("origen"),
                datos.get("factura"),
                datos.get("tipo_comprobante"),
                datos.get("fecha_factura"),
                datos.get("cliente"),
                datos.get("identificacion_fiscal"),
                datos.get("telefono_cliente"),
                datos.get("documento_respaldo"),
                datos.get("metodo_entrega"),
                datos.get("fecha_entrega"),
                datos.get("transportista"),
                datos.get("destinatario"),
                datos.get("telefono_contacto"),
                datos.get("provincia"),
                datos.get("municipio"),
                datos.get("sector"),
                datos.get("direccion"),
                datos.get("referencia"),
                datos.get("numero_guia"),
                datos.get("observacion"),
                subtotal,
                itbis,
                total,
                "Aprobada",
                ahora.isoformat(
                    timespec="seconds"
                ),
                usuario_id
            )
        )

        for linea in lineas:
            con.execute(
                """
                INSERT INTO detalle_despacho
                (
                    despacho_folio,
                    producto_id,
                    cantidad,
                    precio_sin_itbis,
                    tasa_itbis,
                    itbis_unitario,
                    precio_con_itbis,
                    subtotal,
                    itbis_linea,
                    total_linea,
                    motivo_precio,
                    autorizado_por
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?
                )
                """,
                (
                    folio,
                    linea["producto_id"],
                    int(linea["cantidad"]),
                    float(
                        linea["precio_sin_itbis"]
                    ),
                    float(
                        linea["tasa_itbis"]
                    ),
                    float(
                        linea["itbis_unitario"]
                    ),
                    float(
                        linea["precio_con_itbis"]
                    ),
                    float(
                        linea["subtotal"]
                    ),
                    float(
                        linea["itbis_linea"]
                    ),
                    float(
                        linea["total_linea"]
                    ),
                    linea.get(
                        "motivo_precio"
                    ),
                    linea.get(
                        "autorizado_por"
                    )
                )
            )

        reservar_stock_despacho(
            con,
            lineas
        )

        con.execute("COMMIT")

    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise

    return {
        "aprobado": True,
        "folio": folio,
        "subtotal": subtotal,
        "itbis": itbis,
        "total": total
    }
    
