# Guía de la demo · Medallion en Microsoft Fabric con Xistral Madeira Galega

Monta en tu workspace la arquitectura **bronze → silver → gold** con los datos de Xistral Madeira Galega, usando un lakehouse con esquemas, un notebook de PySpark para bronze y **materialized lake views** para silver y gold.

Tiempo aproximado: 20 minutos la primera vez.

## Qué necesitas

- Un workspace con capacidad de Fabric (de pago o de prueba).
- La carpeta `datos/` de este repositorio.
- Los tres notebooks de `demo/notebooks/`.

## 1 · Workspace y lakehouse

1. Crea un workspace, por ejemplo **Xistral · Medallion**. En *Workspace settings → General* puedes subir `assets/workspace-icono.jpg` como imagen (pesa menos de 45 KB, el máximo que admite).
2. En *Workspace settings → Data Engineering/Science → Spark settings*, comprueba que el entorno usa **Runtime 1.3** o superior.
3. Crea un **Lakehouse** llamado `lh_xistral` y deja marcada la opción **Lakehouse schemas**. Las materialized lake views solo funcionan en lakehouses con esquemas.

## 2 · Sube los datos

1. Abre `lh_xistral` y, en **Files**, elige *Upload → Upload folder*.
2. Sube la carpeta `datos/` completa. Debe quedar así:

```
Files/
└── datos/
    ├── bronze/   compras_madera_rollo.csv · produccion_aserradero.csv · lecturas_secaderos.jsonl · ventas_erp.csv
    └── maestros/ proveedores_forestales.csv · productos.csv · clientes.csv
```

## 3 · Importa y ejecuta los notebooks

1. En el workspace, elige *Import → Notebook → From this computer* y sube los tres notebooks de `demo/notebooks/`.
2. En cada notebook, añade `lh_xistral` como **lakehouse predeterminado** (panel *Explorer → Add data items*).
   El workspace queda así:

   ![Workspace con los tres notebooks y el lakehouse](../assets/capturas/00_workspace.png)

3. Ejecútalos en orden:

| Notebook | Qué hace | Resultado |
|---|---|---|
| `01_bronze_ingesta` | Lee los CSV y el JSONL tal cual, todo como texto, añade `_fecha_ingesta` y `_fichero_origen` y activa el *change data feed* | 7 tablas en `bronze` |
| `02_silver_mlv` | Crea las materialized lake views de silver: tipos, fechas, especies, unidades, duplicados y reglas de calidad | 8 vistas en `silver` |
| `03_gold_mlv` | Crea el modelo en estrella y los KPIs | 12 vistas en `gold` |

Con la semilla 42 deberías ver aproximadamente estas cifras:

| Tabla | Filas | Qué ha pasado |
|---|---:|---|
| `bronze.compras_madera_rollo` | 5.953 | Tal y como llega, con duplicados y pesadas negativas |
| `silver.compras_madera` | 5.830 | Sin duplicados; 23 pesadas negativas descartadas por `peso_positivo` |
| `silver.compras_cuarentena` | 23 | Las pesadas apartadas, con su motivo |
| `silver.produccion_aserrado` | 1.798 | 10 lotes con rendimiento imposible descartados |
| `silver.lecturas_secaderos` | 23.225 | 199 lecturas con fallo de sensor descartadas |
| `gold.fact_ventas` | 9.504 | Sin pedidos anulados |
| `gold.ciclos_secado` | 50 | Un ciclo por secadero y lote |

Al final del notebook 01 verás el problema que resuelve silver: la especie llega escrita de **21 formas distintas** en bronze.

<img src="../assets/capturas/01_bronze_especies.png" alt="Recuento por especie en bronze.compras_madera_rollo" width="300">

Al final del notebook 02, la comprobación rápida debe devolver exactamente esto:

<img src="../assets/capturas/02_silver_comprobacion.png" alt="5953 filas en bronze, 5830 en silver y 23 en cuarentena" width="600">

Cada vista muestra además las métricas de su refresco: filas procesadas, filas descartadas y violaciones por restricción.

<img src="../assets/capturas/02_silver_metricas.png" alt="Métricas de refresco de la vista silver.ventas" width="320">

Y el notebook 03 termina con el KPI de coste de la madera por mes y especie:

<img src="../assets/capturas/03_gold_kpi_coste.png" alt="gold.kpi_coste_madera_mensual en Fabric" width="700">

## 4 · Linaje, calidad y refresco

1. En el lakehouse, abre la pestaña **Materialized lake views** del menú superior y elige **Manage**.
2. Verás el **linaje**: bronze → silver → gold, calculado a partir de las propias vistas. Al seleccionar una vista aparecen sus métricas de calidad, como las filas descartadas por cada restricción.

   ![Linaje completo de las materialized lake views en Fabric](../assets/capturas/04_linaje_completo.png)

3. Crea una **programación de refresco** (por ejemplo, diaria). Fabric refresca en orden de dependencias y decide en cada vista si hace un refresco incremental, completo o ninguno.

> No orquestes el refresco desde un notebook: usa la programación del propio lakehouse.

## 5 · Modelo semántico Direct Lake e informe

> **Licencia.** En capacidades menores que F64 (como una F2), crear elementos de Power BI fuera de *My workspace* exige una licencia **Power BI Pro** (o la prueba gratuita de 60 días). El lakehouse, los notebooks y las materialized lake views funcionan con licencia Free.


1. Desde el lakehouse, elige *New semantic model*, llámalo **Xistral · Gold** y selecciona las tablas del esquema `gold`: las cuatro `dim_*` y las tres `fact_*`.
2. Crea las relaciones (muchos a uno):

| Desde | Hacia |
|---|---|
| `fact_compras_madera[fecha]` | `dim_fecha[fecha]` |
| `fact_compras_madera[proveedor_id]` | `dim_proveedor[proveedor_id]` |
| `fact_produccion[fecha]` | `dim_fecha[fecha]` |
| `fact_ventas[fecha]` | `dim_fecha[fecha]` |
| `fact_ventas[producto_id]` | `dim_producto[producto_id]` |
| `fact_ventas[cliente_id]` | `dim_cliente[cliente_id]` |

   Así queda el modelo en estrella:

   ![Modelo semántico Xistral_Gold en estrella](../assets/capturas/05_modelo_estrella.png)

3. Añade las medidas, con una única definición para todo el negocio:

```dax
Toneladas compradas = DIVIDE ( SUM ( fact_compras_madera[peso_kg] ), 1000 )

Coste €/m3 = DIVIDE ( SUM ( fact_compras_madera[importe_eur] ), SUM ( fact_compras_madera[volumen_m3] ) )

% madera certificada =
DIVIDE (
    CALCULATE ( SUM ( fact_compras_madera[peso_kg] ), fact_compras_madera[certificada] = TRUE () ),
    CALCULATE ( SUM ( fact_compras_madera[peso_kg] ), NOT ISBLANK ( fact_compras_madera[certificada] ) )
)

Rendimiento aserrado = DIVIDE ( SUM ( fact_produccion[m3_aserrado_salida] ), SUM ( fact_produccion[m3_rollo_entrada] ) )

Ventas netas = SUM ( fact_ventas[importe_neto_eur] )
```

4. Crea un informe con cuatro tarjetas (las cuatro primeras medidas) y un gráfico de líneas de *Coste €/m3* por `dim_fecha[anio_mes]` y especie.

## Notas

- **Bronze se sobrescribe** en cada ejecución para poder repetir la demo. En producción se carga en modo *append* y nunca se modifica.
- **Zona horaria.** Las lecturas de los secaderos se pasan de hora de Madrid a UTC. Se da por hecho que la sesión de Spark está en UTC, que es la configuración por defecto de Fabric.
- **Para reiniciar la demo**, borra las vistas desde *Manage* o con `DROP MATERIALIZED LAKE VIEW`, empezando por gold, y vuelve a ejecutar los notebooks.
- **Archivos sueltos.** Los mismos pasos están en `demo/codigo/` (`01_bronze.py`, `02_silver.sql`, `03_gold.sql`), por si prefieres copiarlos a mano.
