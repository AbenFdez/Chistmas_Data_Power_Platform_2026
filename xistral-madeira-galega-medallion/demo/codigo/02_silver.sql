-- =====================================================================
-- Xistral Madeira Galega · Capa SILVER
-- Materialized lake views (Spark SQL) sobre las tablas de bronze.
-- Ejecutar en un notebook de Fabric conectado al lakehouse lh_xistral
-- (lakehouse con esquemas). Cada sentencia se puede lanzar en una celda %%sql.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Maestros: tipado y limpieza mínima
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.proveedores
COMMENT "Proveedores forestales tipados"
AS
SELECT
  trim(proveedor_id)                       AS proveedor_id,
  trim(nombre)                             AS nombre,
  trim(tipo)                               AS tipo,
  trim(concello)                           AS concello,
  trim(provincia)                          AS provincia,
  trim(certificacion)                      AS certificacion,
  trim(certificacion) <> 'Ninguna'         AS proveedor_certificado
FROM bronze.proveedores_forestales;

CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.productos
COMMENT "Catálogo de productos tipado"
AS
SELECT
  trim(producto_id)                        AS producto_id,
  trim(descripcion)                        AS descripcion,
  trim(familia)                            AS familia,
  trim(unidad)                             AS unidad,
  CAST(precio_tarifa_eur AS DOUBLE)        AS precio_tarifa_eur
FROM bronze.productos;

CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.clientes
COMMENT "Clientes tipados"
AS
SELECT
  trim(cliente_id)                         AS cliente_id,
  trim(nombre)                             AS nombre,
  trim(sector)                             AS sector,
  trim(localidad)                          AS localidad,
  trim(pais)                               AS pais
FROM bronze.clientes;

-- ---------------------------------------------------------------------
-- Compras de madera en rollo (báscula)
--  · deduplica los envíos dobles
--  · normaliza fecha, especie, decimales con coma y toneladas -> kg
--  · las pesadas negativas o sin fecha no pasan (ON MISMATCH DROP)
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.compras_madera
(
  CONSTRAINT peso_positivo   CHECK (peso_kg > 0)              ON MISMATCH DROP,
  CONSTRAINT fecha_valida    CHECK (fecha_entrada IS NOT NULL) ON MISMATCH DROP,
  CONSTRAINT especie_valida  CHECK (especie IS NOT NULL)       ON MISMATCH DROP
)
COMMENT "Entradas de camión limpias: una fila por pesada válida"
AS
WITH sin_duplicados AS (
  SELECT DISTINCT
    id_entrada, fecha_entrada, proveedor_id, especie, peso_neto, volumen_m3,
    precio_tonelada_eur, humedad_pct, certificada, concello_origen, bascula
  FROM bronze.compras_madera_rollo
),
tipado AS (
  SELECT
    id_entrada,
    coalesce(
      try_to_timestamp(fecha_entrada, 'yyyy-MM-dd HH:mm'),
      try_to_timestamp(fecha_entrada, 'dd/MM/yyyy HH:mm'),
      try_to_timestamp(fecha_entrada, 'dd-MM-yyyy'),
      try_to_timestamp(fecha_entrada, 'yyyyMMdd')
    )                                                             AS fecha_entrada,
    nullif(trim(proveedor_id), '')                                AS proveedor_id,
    CASE
      WHEN lower(especie) RLIKE 'eucal'                           THEN 'Eucalipto'
      WHEN lower(especie) RLIKE 'insigne|radiata'                 THEN 'Pino insigne'
      WHEN lower(especie) RLIKE 'pinaster|pino del pa|pino pais'  THEN 'Pino del país'
      WHEN lower(especie) RLIKE 'casta'                           THEN 'Castaño'
      WHEN lower(especie) RLIKE 'carballo|roble|quercus'          THEN 'Carballo'
    END                                                           AS especie,
    -- "24512" (kg) o "24,5 t" (toneladas)
    CAST(regexp_replace(replace(peso_neto, ',', '.'), '[^0-9.\\-]', '') AS DOUBLE)
      * CASE WHEN lower(peso_neto) RLIKE 't\\s*$' THEN 1000 ELSE 1 END
                                                                  AS peso_kg,
    CAST(nullif(replace(volumen_m3, ',', '.'), '') AS DOUBLE)     AS volumen_m3_bascula,
    CAST(replace(precio_tonelada_eur, ',', '.') AS DOUBLE)        AS precio_tonelada_eur,
    CAST(replace(humedad_pct, ',', '.') AS DOUBLE)                AS humedad_pct,
    CASE
      WHEN upper(trim(certificada)) IN ('S', 'SÍ', 'SI', '1') THEN true
      WHEN upper(trim(certificada)) IN ('N', 'NO', '0')       THEN false
    END                                                           AS certificada,
    trim(concello_origen)                                         AS concello_origen,
    bascula
  FROM sin_duplicados
)
SELECT
  id_entrada,
  fecha_entrada,
  CAST(fecha_entrada AS DATE)                                     AS fecha,
  proveedor_id,
  especie,
  peso_kg,
  -- si la báscula no envía el volumen, se estima con la densidad en verde
  coalesce(
    volumen_m3_bascula,
    round(peso_kg / 1000 / CASE especie
      WHEN 'Eucalipto' THEN 1.05 WHEN 'Pino del país' THEN 0.95
      WHEN 'Pino insigne' THEN 0.92 WHEN 'Castaño' THEN 1.00
      WHEN 'Carballo' THEN 1.10 END, 2)
  )                                                               AS volumen_m3,
  volumen_m3_bascula IS NULL                                      AS volumen_estimado,
  precio_tonelada_eur,
  round(peso_kg / 1000 * precio_tonelada_eur, 2)                  AS importe_eur,
  humedad_pct,
  certificada,
  concello_origen,
  bascula
FROM tipado;

-- Cuarentena: lo que silver aparta, para poder revisarlo (no se pierde)
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.compras_cuarentena
COMMENT "Pesadas descartadas en silver.compras_madera y el motivo"
AS
SELECT
  id_entrada, fecha_entrada, proveedor_id, especie, peso_neto,
  CASE WHEN peso_neto LIKE '-%' THEN 'Pesada negativa'
       ELSE 'Fecha no reconocida' END AS motivo
FROM (SELECT DISTINCT id_entrada, fecha_entrada, proveedor_id, especie, peso_neto
      FROM bronze.compras_madera_rollo) b
WHERE peso_neto LIKE '-%'
   OR coalesce(
        try_to_timestamp(fecha_entrada, 'yyyy-MM-dd HH:mm'),
        try_to_timestamp(fecha_entrada, 'dd/MM/yyyy HH:mm'),
        try_to_timestamp(fecha_entrada, 'dd-MM-yyyy'),
        try_to_timestamp(fecha_entrada, 'yyyyMMdd')) IS NULL;

-- ---------------------------------------------------------------------
-- Producción del aserradero
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.produccion_aserrado
(
  CONSTRAINT rendimiento_posible CHECK (m3_aserrado_salida <= m3_rollo_entrada) ON MISMATCH DROP
)
COMMENT "Lotes de aserrado con especie normalizada y rendimiento"
AS
SELECT
  lote_id,
  to_date(fecha)                                                  AS fecha,
  linea,
  turno,
  CASE
    WHEN lower(especie) RLIKE 'eucal'                           THEN 'Eucalipto'
    WHEN lower(especie) RLIKE 'insigne|radiata'                 THEN 'Pino insigne'
    WHEN lower(especie) RLIKE 'pinaster|pino del pa|pino pais'  THEN 'Pino del país'
    WHEN lower(especie) RLIKE 'casta'                           THEN 'Castaño'
    WHEN lower(especie) RLIKE 'carballo|roble|quercus'          THEN 'Carballo'
  END                                                             AS especie,
  CAST(m3_rollo_entrada   AS DOUBLE)                              AS m3_rollo_entrada,
  CAST(m3_aserrado_salida AS DOUBLE)                              AS m3_aserrado_salida,
  CAST(m3_subproductos    AS DOUBLE)                              AS m3_subproductos,
  CAST(horas_maquina      AS DOUBLE)                              AS horas_maquina,
  round(CAST(m3_aserrado_salida AS DOUBLE) / CAST(m3_rollo_entrada AS DOUBLE), 4)
                                                                  AS rendimiento,
  nullif(trim(incidencia), '')                                    AS incidencia
FROM bronze.produccion_aserradero;

-- ---------------------------------------------------------------------
-- Lecturas de los secaderos (IoT)
--  · ts llega en ISO o en epoch (ms), en hora local -> UTC
--  · fallos de sensor (-999 y nulos) no pasan
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.lecturas_secaderos
(
  CONSTRAINT temperatura_valida CHECK (temperatura_c BETWEEN -20 AND 120)  ON MISMATCH DROP,
  CONSTRAINT humedad_informada  CHECK (humedad_madera_pct IS NOT NULL)    ON MISMATCH DROP
)
COMMENT "Lecturas de secaderos en UTC, sin fallos de sensor"
AS
SELECT
  secadero,
  lote                                                            AS lote_id,
  to_utc_timestamp(
    CASE WHEN ts RLIKE '^[0-9]+$' THEN timestamp_millis(CAST(ts AS BIGINT))
         ELSE to_timestamp(ts) END,
    'Europe/Madrid')                                              AS ts_utc,
  CAST(temperatura_c        AS DOUBLE)                            AS temperatura_c,
  CAST(humedad_relativa_pct AS DOUBLE)                            AS humedad_relativa_pct,
  CAST(humedad_madera_pct   AS DOUBLE)                            AS humedad_madera_pct
FROM bronze.lecturas_secaderos;

-- ---------------------------------------------------------------------
-- Ventas del ERP
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW silver.ventas
(
  CONSTRAINT cantidad_positiva CHECK (cantidad > 0)          ON MISMATCH DROP,
  CONSTRAINT fecha_pedido_ok   CHECK (fecha_pedido IS NOT NULL) ON MISMATCH DROP
)
COMMENT "Líneas de pedido normalizadas con importe neto"
AS
SELECT
  pedido_id,
  CAST(linea AS INT)                                              AS linea,
  CAST(coalesce(try_to_timestamp(fecha_pedido, 'yyyy-MM-dd'),
                try_to_timestamp(fecha_pedido, 'dd/MM/yyyy')) AS DATE) AS fecha_pedido,
  cliente_id,
  producto_id,
  CAST(replace(cantidad, ',', '.') AS DOUBLE)                     AS cantidad,
  CASE WHEN lower(trim(unidad)) IN ('m3', 'm³') THEN 'm3'
       ELSE lower(trim(unidad)) END                               AS unidad,
  CAST(replace(precio_unitario_eur, ',', '.') AS DOUBLE)          AS precio_unitario_eur,
  CAST(descuento_pct AS INT)                                      AS descuento_pct,
  round(CAST(replace(cantidad, ',', '.') AS DOUBLE)
        * CAST(replace(precio_unitario_eur, ',', '.') AS DOUBLE)
        * (1 - CAST(descuento_pct AS INT) / 100), 2)              AS importe_neto_eur,
  initcap(lower(trim(estado)))                                    AS estado,
  pais
FROM bronze.ventas_erp;
