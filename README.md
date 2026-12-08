# Xistral Madeira Galega · Datos de ejemplo para la demo medallion en Microsoft Fabric

![Portada de la demo](xistral-madeira-galega-medallion/assets/portada.jpg)

<img src="xistral-madeira-galega-medallion/assets/logo-xistral.png" alt="Logo de Xistral Madeira Galega" width="220">

**Xistral Madeira Galega S.L.** es una empresa **ficticia** que se usa en la charla *Bronze, Silver y Gold: arquitectura medallion en Microsoft Fabric* (Christmas Power Data Platform 2026). Es una maderera gallega que compra madera en rollo a montes de Galicia y la procesa en su aserradero. Después la seca y vende madera aserrada, palés y biomasa (pellet, astilla y serrín).

Todos los datos son sintéticos y se generan con `generar_datos.py`. Ningún nombre, cifra o persona corresponde a la realidad.

```bash
cd xistral-madeira-galega-medallion
python generar_datos.py            # semilla 42 por defecto, resultado reproducible
python generar_datos.py --semilla 7
```

Periodo: **enero de 2025 a octubre de 2026**. Las lecturas de los secaderos cubren solo **septiembre y octubre de 2026**.

## Estructura

Todo está dentro de `xistral-madeira-galega-medallion/`:

```
assets/
├── portada.jpg                    imagen de portada del repositorio
├── logo-xistral.png               logo de la empresa ficticia
└── workspace-icono.jpg            imagen del workspace de Fabric (400×400, <45 KB)
demo/
├── GUIA_DEMO.md                   guía paso a paso para montarlo en Fabric
├── notebooks/                     → impórtalos en tu workspace
│   ├── 01_bronze_ingesta.ipynb    ficheros → tablas Delta de bronze (PySpark)
│   ├── 02_silver_mlv.ipynb        materialized lake views de silver
│   └── 03_gold_mlv.ipynb          materialized lake views de gold (estrella y KPIs)
└── codigo/                        el mismo código en ficheros sueltos
    ├── 01_bronze.py
    ├── 02_silver.sql
    └── 03_gold.sql
datos/
├── maestros/                       → se cargan casi tal cual
│   ├── proveedores_forestales.csv  45 proveedores (CMVMC, particulares, cooperativas, rematantes)
│   ├── productos.csv               15 productos (madera aserrada, palés, biomasa)
│   └── clientes.csv                90 clientes (ES, PT, FR)
└── bronze/                         → datos «tal y como llegan», con problemas de calidad
    ├── compras_madera_rollo.csv    ~6.000 entradas de camión por báscula (separador ;)
    ├── produccion_aserradero.csv   ~1.800 lotes de aserrado (2 líneas × 2 turnos)
    ├── lecturas_secaderos.jsonl    ~23.000 lecturas cada 15 min de 4 secaderos
    └── ventas_erp.csv              ~10.000 líneas de pedido del ERP
```

## ▶️ Monta la demo en Fabric

1. Crea un lakehouse **con esquemas** (`lh_xistral`) y sube la carpeta `xistral-madeira-galega-medallion/datos/` a `Files/`.
2. Importa los notebooks de `xistral-madeira-galega-medallion/demo/notebooks/` y ejecútalos en orden: **01 bronze → 02 silver → 03 gold**.
3. En el lakehouse, abre *Materialized lake views → Manage* para ver el linaje, la calidad y programar el refresco.

Todos los detalles, las cifras esperadas y las medidas DAX del modelo Direct Lake están en [demo/GUIA_DEMO.md](xistral-madeira-galega-medallion/demo/GUIA_DEMO.md).

## Problemas de calidad intencionados (se limpian en silver)

| Fichero | Problema | Tratamiento en silver |
|---|---|---|
| compras_madera_rollo | Fechas en 4 formatos (`2025-03-04 08:15`, `04/03/2025 08:15`, `04-03-2025`, `20250304`) | Normalizar a timestamp |
| compras_madera_rollo | Especie escrita de ~20 formas (`EUCALIPTO`, `Eucalyptus globulus`, `pino del pais`…) | Mapear a 5 especies canónicas |
| compras_madera_rollo | Decimales con coma en ~15 % de los valores | Convertir a número |
| compras_madera_rollo | Peso en kg y a veces en toneladas (`24,5 t`) | Unificar en kg |
| compras_madera_rollo | Duplicados por doble envío (~1,5 %) y pesadas negativas | Deduplicar y descartar |
| compras_madera_rollo | `certificada` como `S`, `Sí`, `SI`, `1`, `N`, `No`, `0` o vacío | Booleano (vacío = desconocido) |
| compras_madera_rollo | Volumen o proveedor vacíos en algunas filas | Calcular el volumen por densidad o marcar la fila |
| produccion_aserradero | Especie sin normalizar | Mismo mapeo que en compras |
| produccion_aserradero | Lotes con rendimiento > 100 % (salida > entrada) | Restricción de calidad: descartar |
| lecturas_secaderos | `ts` en ISO y a veces en epoch (ms), en hora local | Timestamp en UTC |
| lecturas_secaderos | Fallos de sensor: `-999` y nulos | Descartar o marcar |
| lecturas_secaderos | Campo nuevo `firmware` en algunas lecturas (evolución de esquema) | Ignorar o incorporar |
| ventas_erp | Fechas en ISO y `dd/mm/aaaa` | Normalizar |
| ventas_erp | Unidades `m3`, `M3`, `m³`, `UD`, `T` | Normalizar |
| ventas_erp | Estado `Entregado` / `ENTREGADO`, `Anulado` / `anulado` | Normalizar y excluir anulados en gold |

## Ideas para gold

- **Rendimiento de aserrado** por especie, línea y mes (m³ aserrado / m³ en rollo).
- **Coste de la madera** por m³ y por especie, y su evolución.
- **Porcentaje de madera certificada** (FSC/PEFC) comprada, por concello y proveedor.
- **Ventas** por familia, cliente y país, sin contar los pedidos anulados.
- **Ciclos de secado**: duración y humedad final de la madera por secadero y lote.

## 📚 Aprende más en Microsoft Learn

Para montar la arquitectura medallion con estos datos:

| Tema | Recurso |
| --- | --- |
| Medallion | [Arquitectura medallion en Fabric con OneLake](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture?wt.mc_id=studentamb_637257) |
| Medallion | [Módulo: organizar un lakehouse con la arquitectura medallion](https://learn.microsoft.com/training/modules/describe-medallion-architecture?wt.mc_id=studentamb_637257) |
| Lakehouse | [Ruta: implementar un lakehouse con Microsoft Fabric](https://learn.microsoft.com/training/paths/implement-lakehouse-microsoft-fabric?wt.mc_id=studentamb_637257) |
| Spark | [Módulo: usar Apache Spark en Microsoft Fabric](https://learn.microsoft.com/training/modules/use-apache-spark-work-files-lakehouse?wt.mc_id=studentamb_637257) |
| Delta | [Módulo: trabajar con tablas Delta en Fabric](https://learn.microsoft.com/training/modules/work-delta-lake-tables-fabric?wt.mc_id=studentamb_637257) |
| Fabric | [Ruta: introducción a Microsoft Fabric](https://learn.microsoft.com/training/paths/get-started-fabric?wt.mc_id=studentamb_637257) |

<sub>Enlaces compartidos como Microsoft Learn Student Ambassador.</sub>
