# =====================================================================
# Xistral Madeira Galega · Capa BRONZE
# Carga los ficheros de Files/datos a tablas Delta del esquema bronze,
# tal y como llegan: todo como texto, sin limpiar, con metadatos de carga.
# Ejecutar en un notebook de Fabric (PySpark) con lh_xistral como lakehouse
# predeterminado.
# =====================================================================
from pyspark.sql import functions as F

RUTA = "Files/datos"   # carpeta donde subiste la carpeta datos/ del repositorio

for esquema in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {esquema}")


def guardar_bronze(df, tabla):
    """Añade metadatos de carga y guarda la tabla Delta en bronze."""
    (df.select("*",
               F.current_timestamp().alias("_fecha_ingesta"),
               F.col("_metadata.file_path").alias("_fichero_origen"))
       .write.mode("overwrite")          # en producción: append; aquí, para poder repetir la demo
       .option("overwriteSchema", "true")
       .format("delta")
       .saveAsTable(f"bronze.{tabla}"))
    # Change data feed: permite a las materialized lake views refrescar de forma incremental
    spark.sql(f"ALTER TABLE bronze.{tabla} SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
    print(f"bronze.{tabla}: {spark.table(f'bronze.{tabla}').count():,} filas")


def leer_csv(fichero, separador=","):
    return (spark.read
            .option("header", "true")
            .option("sep", separador)
            .option("inferSchema", "false")   # todo como texto: bronze no interpreta
            .option("encoding", "UTF-8")
            .csv(f"{RUTA}/{fichero}"))


# Maestros
guardar_bronze(leer_csv("maestros/proveedores_forestales.csv"), "proveedores_forestales")
guardar_bronze(leer_csv("maestros/productos.csv"), "productos")
guardar_bronze(leer_csv("maestros/clientes.csv"), "clientes")

# Transaccionales
guardar_bronze(leer_csv("bronze/compras_madera_rollo.csv", ";"), "compras_madera_rollo")
guardar_bronze(leer_csv("bronze/produccion_aserradero.csv"), "produccion_aserradero")
guardar_bronze(leer_csv("bronze/ventas_erp.csv"), "ventas_erp")
guardar_bronze(
    spark.read.option("primitivesAsString", "true").json(f"{RUTA}/bronze/lecturas_secaderos.jsonl"),
    "lecturas_secaderos")
