
PRAGMA foreign_keys = ON;

-- =========================================================
-- PRODUCTOS
-- =========================================================
CREATE TABLE IF NOT EXISTS productos (
    id              TEXT PRIMARY KEY,                       
    nombre          TEXT NOT NULL,
    marca           TEXT,
    stock_actual    INTEGER NOT NULL DEFAULT 0
                    CHECK (stock_actual >= 0),
    stock_reservado INTEGER NOT NULL DEFAULT 0
                CHECK (stock_reservado >= 0),
    stock_minimo    INTEGER NOT NULL DEFAULT 0
                    CHECK (stock_minimo >= 0),
    stock_maximo    INTEGER
                    CHECK (
                        stock_maximo IS NULL
                        OR stock_maximo >= stock_minimo
                    ),
   perecedero      INTEGER NOT NULL DEFAULT 0
                CHECK (perecedero IN (0, 1)),

precio_venta    REAL NOT NULL DEFAULT 0
                CHECK (precio_venta >= 0),

costo_referencia REAL NOT NULL DEFAULT 0
                 CHECK (costo_referencia >= 0),

tasa_itbis      REAL NOT NULL DEFAULT 0.18
                CHECK (tasa_itbis IN (0, 0.16, 0.18))
);

-- =========================================================
-- USUARIOS
-- =========================================================
CREATE TABLE IF NOT EXISTS usuarios (
    id                  TEXT PRIMARY KEY,                   
    nombre              TEXT NOT NULL,
    correo              TEXT UNIQUE,
    contrasena_hash     TEXT,
    rol                 TEXT NOT NULL
                        CHECK (rol IN ('Administrador', 'Empleado')),
    estado              TEXT NOT NULL DEFAULT 'Activo'
                        CHECK (estado IN ('Activo', 'Inactivo')),
    observaciones       TEXT
);

-- =========================================================
-- PROVEEDORES
-- =========================================================
CREATE TABLE IF NOT EXISTS proveedores (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre          TEXT NOT NULL,
    rnc             TEXT UNIQUE,
    contacto        TEXT,
    telefono        TEXT,
    correo          TEXT,
    direccion       TEXT,
    estado          TEXT NOT NULL DEFAULT 'Activo'
                    CHECK (estado IN ('Activo', 'Inactivo')),
    observaciones   TEXT
);

-- =========================================================
-- TIPOS DE MOVIMIENTO
-- =========================================================
CREATE TABLE IF NOT EXISTS tipos_movimiento (
    codigo          TEXT PRIMARY KEY,                       
    nombre          TEXT NOT NULL,
    direccion       TEXT NOT NULL
                    CHECK (direccion IN ('ENTRADA', 'SALIDA')),
    restringido     INTEGER NOT NULL DEFAULT 0
                    CHECK (restringido IN (0, 1))
);

-- =========================================================
-- MOVIMIENTOS
-- Historial único de entradas y salidas.
-- =========================================================
CREATE TABLE IF NOT EXISTS movimientos (
    folio               TEXT PRIMARY KEY,                  
    producto_id         TEXT NOT NULL,
    tipo_codigo         TEXT NOT NULL,
    cantidad            INTEGER NOT NULL
                        CHECK (cantidad >= 0),
    fecha_hora          TEXT NOT NULL,                     
    usuario_id          TEXT NOT NULL,
    referencia          TEXT,
    estado              TEXT NOT NULL
                        CHECK (estado IN ('Aprobado', 'Rechazado')),
    motivo_rechazo      TEXT,
    stock_anterior      INTEGER NOT NULL
                        CHECK (stock_anterior >= 0),
    stock_resultante    INTEGER NOT NULL
                        CHECK (stock_resultante >= 0),

    FOREIGN KEY (producto_id)
        REFERENCES productos(id)
        ON DELETE RESTRICT,

    FOREIGN KEY (tipo_codigo)
        REFERENCES tipos_movimiento(codigo)
        ON DELETE RESTRICT,

    FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON DELETE RESTRICT
);

-- =========================================================
-- DETALLE DE MOVIMIENTO
-- =========================================================
CREATE TABLE IF NOT EXISTS detalle_movimiento (
    folio                   TEXT PRIMARY KEY,
    proveedor_id            INTEGER,

    factura                 TEXT,
    costo_unitario          NUMERIC CHECK (
                                costo_unitario IS NULL
                                OR costo_unitario > 0
                            ),
    total_compra            NUMERIC CHECK (
                                total_compra IS NULL
                                OR total_compra >= 0
                            ),

    precio_unitario         REAL,
    tasa_itbis              REAL,
    subtotal_venta          REAL,
    itbis_venta             REAL,
    total_venta             REAL,

    destino                 TEXT,
    destinatario            TEXT,
    origen                  TEXT,
    donante                 TEXT,
    motivo                  TEXT,
    causa                   TEXT,
    autorizacion            TEXT,
    estado_devuelto         TEXT,

    fecha_corte             TEXT,
    fecha_vencimiento       TEXT,
    observacion             TEXT,

    FOREIGN KEY (folio)
        REFERENCES movimientos(folio)
        ON DELETE RESTRICT,

    FOREIGN KEY (proveedor_id)
        REFERENCES proveedores(id)
        ON DELETE RESTRICT
);

-- =========================================================
-- LOTES
-- Para productos perecederos.
-- =========================================================
CREATE TABLE IF NOT EXISTS lotes (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id         TEXT NOT NULL,
    folio_entrada       TEXT NOT NULL UNIQUE,
    numero_lote         TEXT NOT NULL,
    fecha_vencimiento   TEXT NOT NULL,
    cantidad_ingresada  INTEGER NOT NULL
                        CHECK (cantidad_ingresada > 0),

    FOREIGN KEY (producto_id)
        REFERENCES productos(id)
        ON DELETE RESTRICT,

    FOREIGN KEY (folio_entrada)
        REFERENCES movimientos(folio)
        ON DELETE RESTRICT
);

-- =========================================================
-- DESPACHOS
-- =========================================================
CREATE TABLE IF NOT EXISTS despachos (
    folio                   TEXT PRIMARY KEY,
    origen                  TEXT NOT NULL
                            CHECK (
                                origen IN (
                                    'TD-01',
                                    'TD-02',
                                    'TD-03'
                                )
                            ),

    factura                 TEXT,
    tipo_comprobante        TEXT,
    fecha_factura           TEXT,

    cliente                 TEXT NOT NULL,
    identificacion_fiscal   TEXT,
    telefono_cliente        TEXT,
    documento_respaldo      TEXT,

    metodo_entrega          TEXT NOT NULL
                            CHECK (
                                metodo_entrega IN (
                                    'DOMICILIO',
                                    'TRANSPORTISTA',
                                    'RETIRO'
                                )
                            ),

    fecha_entrega           TEXT NOT NULL,
    transportista           TEXT,
    destinatario            TEXT,
    telefono_contacto       TEXT NOT NULL,

    provincia               TEXT,
    municipio               TEXT,
    sector                  TEXT,
    direccion               TEXT,
    referencia              TEXT,
    numero_guia             TEXT,
    observacion             TEXT,

    subtotal                REAL NOT NULL DEFAULT 0
                            CHECK (subtotal >= 0),

    itbis                   REAL NOT NULL DEFAULT 0
                            CHECK (itbis >= 0),

    total                   REAL NOT NULL DEFAULT 0
                            CHECK (total >= 0),

    estado                  TEXT NOT NULL DEFAULT 'Aprobada',

    fecha_hora              TEXT NOT NULL,
    usuario_id              TEXT NOT NULL,

    FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON DELETE RESTRICT
);


-- =========================================================
-- DETALLE DE DESPACHO
-- =========================================================
CREATE TABLE IF NOT EXISTS detalle_despacho (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    despacho_folio      TEXT NOT NULL,
    producto_id         TEXT NOT NULL,

    cantidad            INTEGER NOT NULL
                        CHECK (cantidad > 0),

    precio_sin_itbis    REAL NOT NULL
                        CHECK (precio_sin_itbis >= 0),

    tasa_itbis          REAL NOT NULL
                        CHECK (
                            tasa_itbis IN (
                                0,
                                0.16,
                                0.18
                            )
                        ),

    itbis_unitario      REAL NOT NULL
                        CHECK (itbis_unitario >= 0),

    precio_con_itbis    REAL NOT NULL
                        CHECK (precio_con_itbis >= 0),

    subtotal            REAL NOT NULL
                        CHECK (subtotal >= 0),

    itbis_linea         REAL NOT NULL
                        CHECK (itbis_linea >= 0),

    total_linea         REAL NOT NULL
                        CHECK (total_linea >= 0),

    motivo_precio       TEXT,
    autorizado_por      TEXT,

    FOREIGN KEY (despacho_folio)
        REFERENCES despachos(folio)
        ON DELETE RESTRICT,

    FOREIGN KEY (producto_id)
        REFERENCES productos(id)
        ON DELETE RESTRICT
);

-- =========================================================
-- ÍNDICES
-- =========================================================

CREATE INDEX IF NOT EXISTS ix_mov_producto
ON movimientos(producto_id);

CREATE INDEX IF NOT EXISTS ix_mov_tipo
ON movimientos(tipo_codigo);

CREATE INDEX IF NOT EXISTS ix_mov_fecha
ON movimientos(fecha_hora);

CREATE INDEX IF NOT EXISTS ix_mov_usuario
ON movimientos(usuario_id);

CREATE INDEX IF NOT EXISTS ix_det_proveedor_factura
ON detalle_movimiento(proveedor_id, factura);

CREATE INDEX IF NOT EXISTS ix_lotes_producto
ON lotes(producto_id);

CREATE INDEX IF NOT EXISTS ix_lotes_vence
ON lotes(fecha_vencimiento);
