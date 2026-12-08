-- =====================================================================
-- Xistral Madeira Galega · Capa GOLD
-- Modelo en estrella y KPIs como materialized lake views sobre silver.
-- Fabric ordena el refresco por dependencias: bronze -> silver -> gold.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Dimensiones
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.dim_proveedor
COMMENT "Proveedores forestales"
AS
SELECT proveedor_id, nombre, tipo, concello, provincia, certificacion, proveedor_certificado
FROM silver.proveedores;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.dim_producto
COMMENT "Productos"
AS
SELECT producto_id, descripcion, familia, unidad, precio_tarifa_eur
FROM silver.productos;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.dim_cliente
COMMENT "Clientes"
AS
SELECT cliente_id, nombre, sector, localidad, pais
FROM silver.clientes;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.dim_fecha
COMMENT "Calendario 2025-2026"
AS
SELECT
  fecha,
  year(fecha)                                   AS anio,
  month(fecha)                                  AS mes,
  date_format(fecha, 'yyyy-MM')                 AS anio_mes,
  quarter(fecha)                                AS trimestre,
  dayofweek(fecha) IN (1, 7)                    AS fin_de_semana
FROM (
  SELECT explode(sequence(min(fecha), max(fecha), interval 1 day)) AS fecha
  FROM silver.compras_madera
);

-- ---------------------------------------------------------------------
-- Hechos
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.fact_compras_madera
COMMENT "Una fila por pesada válida"
AS
SELECT id_entrada, fecha, proveedor_id, especie, concello_origen,
       peso_kg, volumen_m3, volumen_estimado, importe_eur, humedad_pct, certificada
FROM silver.compras_madera;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.fact_produccion
COMMENT "Una fila por lote de aserrado"
AS
SELECT lote_id, fecha, linea, turno, especie,
       m3_rollo_entrada, m3_aserrado_salida, m3_subproductos, horas_maquina, incidencia
FROM silver.produccion_aserrado;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.fact_ventas
COMMENT "Líneas de venta no anuladas"
AS
SELECT pedido_id, linea, fecha_pedido AS fecha, cliente_id, producto_id,
       cantidad, unidad, importe_neto_eur, estado, pais
FROM silver.ventas
WHERE estado <> 'Anulado';

-- ---------------------------------------------------------------------
-- KPIs con una única definición
-- ---------------------------------------------------------------------
CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.kpi_coste_madera_mensual
COMMENT "Coste de la madera en rollo por mes y especie"
AS
SELECT
  date_format(fecha, 'yyyy-MM')                          AS anio_mes,
  especie,
  count(*)                                               AS camiones,
  round(sum(peso_kg) / 1000, 1)                          AS toneladas,
  round(sum(volumen_m3), 1)                              AS m3,
  round(sum(importe_eur), 2)                             AS importe_eur,
  round(sum(importe_eur) / sum(volumen_m3), 2)           AS coste_eur_m3,
  round(sum(importe_eur) / (sum(peso_kg) / 1000), 2)     AS coste_eur_t
FROM silver.compras_madera
GROUP BY date_format(fecha, 'yyyy-MM'), especie;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.kpi_madera_certificada_mensual
COMMENT "Porcentaje de toneladas compradas con certificación FSC o PEFC"
AS
SELECT
  date_format(fecha, 'yyyy-MM')                                        AS anio_mes,
  round(sum(peso_kg) / 1000, 1)                                        AS toneladas,
  round(sum(CASE WHEN certificada THEN peso_kg ELSE 0 END) / 1000, 1)  AS toneladas_certificadas,
  round(sum(CASE WHEN certificada IS NULL THEN peso_kg ELSE 0 END) / 1000, 1)
                                                                       AS toneladas_sin_dato,
  round(100 * sum(CASE WHEN certificada THEN peso_kg ELSE 0 END)
        / sum(CASE WHEN certificada IS NOT NULL THEN peso_kg END), 1)  AS pct_certificada
FROM silver.compras_madera
GROUP BY date_format(fecha, 'yyyy-MM');

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.kpi_rendimiento_aserrado_mensual
COMMENT "m3 aserrados por m3 de madera en rollo, por mes, especie y línea"
AS
SELECT
  date_format(fecha, 'yyyy-MM')                                  AS anio_mes,
  especie,
  linea,
  count(*)                                                       AS lotes,
  round(sum(m3_rollo_entrada), 1)                                AS m3_rollo,
  round(sum(m3_aserrado_salida), 1)                              AS m3_aserrado,
  round(sum(m3_aserrado_salida) / sum(m3_rollo_entrada), 4)      AS rendimiento,
  round(sum(m3_aserrado_salida) / sum(horas_maquina), 2)         AS m3_por_hora
FROM silver.produccion_aserrado
GROUP BY date_format(fecha, 'yyyy-MM'), especie, linea;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.kpi_ventas_mensuales
COMMENT "Ventas netas por mes, familia y país"
AS
SELECT
  date_format(v.fecha_pedido, 'yyyy-MM')     AS anio_mes,
  p.familia,
  v.pais,
  count(DISTINCT v.pedido_id)                AS pedidos,
  round(sum(v.importe_neto_eur), 2)          AS importe_neto_eur
FROM silver.ventas v
LEFT JOIN silver.productos p ON v.producto_id = p.producto_id
WHERE v.estado <> 'Anulado'
GROUP BY date_format(v.fecha_pedido, 'yyyy-MM'), p.familia, v.pais;

CREATE OR REPLACE MATERIALIZED LAKE VIEW gold.ciclos_secado
COMMENT "Un ciclo por secadero y lote: duración y humedad final de la madera"
AS
SELECT
  secadero,
  lote_id,
  min(ts_utc)                                                   AS inicio_utc,
  max(ts_utc)                                                   AS fin_utc,
  round((unix_timestamp(max(ts_utc)) - unix_timestamp(min(ts_utc))) / 3600, 1)
                                                                AS horas,
  max_by(humedad_madera_pct, ts_utc)                            AS humedad_final_pct,
  round(max(temperatura_c), 1)                                  AS temperatura_max_c
FROM silver.lecturas_secaderos
GROUP BY secadero, lote_id;
