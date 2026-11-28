"""
Generador de datos sintéticos para la demo de arquitectura medallion en Microsoft Fabric.

Empresa ficticia: Xistral Madeira Galega S.L., una maderera gallega con aserradero, secaderos
y fábrica de palés y pellet. Todos los datos son inventados.

Genera dos tipos de ficheros en ./datos:
  - maestros/      : proveedores forestales, productos y clientes (casi limpios)
  - bronze/        : compras de madera en rollo, producción del aserradero, lecturas de
                     secaderos (JSONL) y líneas de venta del ERP, con problemas de calidad
                     intencionados para limpiarlos en silver.

Uso:  python generar_datos.py  [--semilla 42]
"""
import argparse, csv, json, os, random
from datetime import date, datetime, timedelta

p = argparse.ArgumentParser(); p.add_argument("--semilla", type=int, default=42)
args = p.parse_args(); rnd = random.Random(args.semilla)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
os.makedirs(f"{OUT}/maestros", exist_ok=True); os.makedirs(f"{OUT}/bronze", exist_ok=True)

INICIO, FIN = date(2025, 1, 1), date(2026, 10, 31)

def write_csv(path, header, rows, delim=","):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=delim); w.writerow(header); w.writerows(rows)

def dias(a, b):
    d = a
    while d <= b:
        yield d; d += timedelta(days=1)

# ----------------------------------------------------------------- maestros
CONCELLOS = [("Lalín", "Pontevedra"), ("A Estrada", "Pontevedra"), ("Silleda", "Pontevedra"),
             ("Forcarei", "Pontevedra"), ("Ponteareas", "Pontevedra"), ("Santa Comba", "A Coruña"),
             ("Mazaricos", "A Coruña"), ("As Pontes", "A Coruña"), ("Ortigueira", "A Coruña"),
             ("Vilalba", "Lugo"), ("Guitiriz", "Lugo"), ("Monterroso", "Lugo"), ("A Fonsagrada", "Lugo"),
             ("O Carballiño", "Ourense"), ("Maceda", "Ourense"), ("Viana do Bolo", "Ourense")]
PARROQUIAS = ["Vilanova", "Santa Baia", "San Martiño", "Covelo", "Brántega", "Moreira", "Cereixo",
              "Ferreiros", "Outeiro", "Laxe", "Fontao", "Carballeda", "Seixo", "Lamas", "Pereira",
              "Castro", "Penela", "Souto", "Barreiro", "Cortegada"]
TIPOS = ["CMVMC", "Propietario particular", "Cooperativa forestal", "Rematante"]

proveedores = []
for i in range(1, 46):
    tipo = rnd.choices(TIPOS, [0.35, 0.3, 0.15, 0.2])[0]
    conc, prov = rnd.choice(CONCELLOS); parr = rnd.choice(PARROQUIAS)
    if tipo == "CMVMC": nombre = f"CMVMC de {parr}"
    elif tipo == "Cooperativa forestal": nombre = f"Cooperativa Forestal {parr}"
    elif tipo == "Rematante": nombre = f"Rematantes {parr} S.L."
    else: nombre = f"Propietario {i:03d} ({parr})"
    cert = rnd.choices(["FSC", "PEFC", "FSC+PEFC", "Ninguna"], [0.2, 0.3, 0.1, 0.4])[0]
    proveedores.append([f"PF{i:03d}", nombre, tipo, conc, prov, cert])
write_csv(f"{OUT}/maestros/proveedores_forestales.csv",
          ["proveedor_id", "nombre", "tipo", "concello", "provincia", "certificacion"], proveedores)

# especie canónica -> (peso, precio €/t, densidad t/m3 verde, variantes sucias)
ESPECIES = {
    "Eucalipto":      (0.55, 48, 1.05, ["Eucalipto", "EUCALIPTO", "eucalipto ", "Eucalyptus globulus", "Eucalipto blanco"]),
    "Pino del país":  (0.22, 42, 0.95, ["Pino del país", "Pino pinaster", "PINO PAIS", "pino del pais"]),
    "Pino insigne":   (0.15, 45, 0.92, ["Pino insigne", "Pinus radiata", "P. insigne", "PINO INSIGNE"]),
    "Castaño":        (0.05, 70, 1.00, ["Castaño", "CASTAÑO", "castano", "Castanea sativa"]),
    "Carballo":       (0.03, 85, 1.10, ["Carballo", "Roble", "Quercus robur", "CARBALLO"]),
}
ESP = list(ESPECIES)

PRODUCTOS = [
    ("PR-TAB-25", "Tablón pino 25 mm", "Madera aserrada", "m3", 290), ("PR-TAB-50", "Tablón pino 50 mm", "Madera aserrada", "m3", 305),
    ("PR-VIG-EUC", "Viga eucalipto estructural", "Madera aserrada", "m3", 420), ("PR-LIS-CAS", "Listón castaño", "Madera aserrada", "m3", 610),
    ("PR-TAR-CAR", "Tarima carballo", "Madera aserrada", "m3", 980), ("PR-ENC-PIN", "Tabla encofrado pino", "Madera aserrada", "m3", 230),
    ("PL-EUR", "Palé europeo EPAL", "Palés", "ud", 11.5), ("PL-AMR", "Palé americano 1200x1000", "Palés", "ud", 12.8),
    ("PL-MED", "Medio palé 800x600", "Palés", "ud", 7.9), ("PL-ESP", "Palé a medida", "Palés", "ud", 16.4),
    ("PE-15", "Pellet ENplus A1 saco 15 kg", "Biomasa", "ud", 5.4), ("PE-GRA", "Pellet a granel", "Biomasa", "t", 285),
    ("BI-AST", "Astilla forestal", "Biomasa", "t", 75), ("BI-SER", "Serrín", "Biomasa", "t", 48),
    ("BI-COR", "Corteza triturada", "Biomasa", "t", 35),
]
write_csv(f"{OUT}/maestros/productos.csv", ["producto_id", "descripcion", "familia", "unidad", "precio_tarifa_eur"], PRODUCTOS)

SECTORES = [("Carpintería", "ES"), ("Constructora", "ES"), ("Fabricante de muebles", "ES"),
            ("Distribuidor de madera", "ES"), ("Logística", "ES"), ("Distribuidor de biomasa", "ES"),
            ("Distribuidor de madera", "PT"), ("Logística", "PT"), ("Fabricante de muebles", "FR")]
clientes = []
for i in range(1, 91):
    sec, pais = rnd.choices(SECTORES, [0.2, 0.15, 0.1, 0.12, 0.13, 0.1, 0.1, 0.06, 0.04])[0]
    conc = rnd.choice(CONCELLOS)[0] if pais == "ES" else {"PT": "Braga", "FR": "Bayonne"}[pais]
    clientes.append([f"CL{i:04d}", f"Cliente {i:04d} ({sec})", sec, conc, pais])
write_csv(f"{OUT}/maestros/clientes.csv", ["cliente_id", "nombre", "sector", "localidad", "pais"], clientes)

# ----------------------------------------------------------------- bronze: compras de madera en rollo
def fecha_sucia(dt):
    f = rnd.random()
    if f < 0.70: return dt.strftime("%Y-%m-%d %H:%M")
    if f < 0.88: return dt.strftime("%d/%m/%Y %H:%M")
    if f < 0.97: return dt.strftime("%d-%m-%Y")
    return dt.strftime("%Y%m%d")

def dec(x, nd=2):  # a veces con coma decimal
    s = f"{x:.{nd}f}"
    return s.replace(".", ",") if rnd.random() < 0.15 else s

compras, n = [], 0
for d in dias(INICIO, FIN):
    if d.weekday() == 6: continue
    lluvia = 0.6 if d.month in (12, 1, 2) else 1.0  # menos corta en invierno
    for _ in range(int(rnd.gauss(13, 3) * lluvia * (0.4 if d.weekday() == 5 else 1))):
        n += 1
        prov = rnd.choice(proveedores)
        esp = rnd.choices(ESP, [v[0] for v in ESPECIES.values()])[0]
        _, precio, dens, variantes = ESPECIES[esp]
        ts = datetime(d.year, d.month, d.day, rnd.randint(6, 18), rnd.randint(0, 59))
        neto_t = max(8, rnd.gauss(24, 3.5))
        precio_t = precio * rnd.uniform(0.9, 1.12) * (1 + 0.04 * (d.year - 2025))
        hum = rnd.uniform(38, 55)
        peso = dec(neto_t * 1000, 0) if rnd.random() > 0.04 else f"{neto_t:.1f} t".replace(".", ",")  # unidades mezcladas
        vol = dec(neto_t / dens, 2) if rnd.random() > 0.03 else ""
        cert = {"FSC": "S", "PEFC": "S", "FSC+PEFC": "S", "Ninguna": "N"}[prov[5]]
        cert = rnd.choice({"S": ["S", "Sí", "SI", "1"], "N": ["N", "No", "0", ""]}[cert])
        row = [f"ENT-{n:06d}", fecha_sucia(ts), prov[0] if rnd.random() > 0.01 else "",
               rnd.choice(variantes), peso, vol, dec(precio_t, 2), dec(hum, 1), cert, prov[3],
               rnd.choice(["BASCULA-1", "BASCULA-2"])]
        compras.append(row)
        if rnd.random() < 0.015: compras.append(list(row))           # duplicados por doble envío
        if rnd.random() < 0.003: row2 = list(row); row2[4] = "-" + str(row[4]); compras.append(row2)  # pesadas negativas
write_csv(f"{OUT}/bronze/compras_madera_rollo.csv",
          ["id_entrada", "fecha_entrada", "proveedor_id", "especie", "peso_neto", "volumen_m3",
           "precio_tonelada_eur", "humedad_pct", "certificada", "concello_origen", "bascula"],
          compras, delim=";")

# ----------------------------------------------------------------- bronze: producción del aserradero
prod, lote_n = [], 0
for d in dias(INICIO, FIN):
    if d.weekday() >= 5: continue
    for linea in ("L1", "L2"):
        for turno in ("M", "T"):
            if rnd.random() < 0.06: continue  # paradas
            lote_n += 1
            esp = rnd.choices(ESP, [0.45, 0.28, 0.2, 0.04, 0.03])[0]
            entrada = rnd.uniform(38, 62)
            rend = {"Eucalipto": 0.48, "Pino del país": 0.55, "Pino insigne": 0.58, "Castaño": 0.45, "Carballo": 0.42}[esp]
            salida = entrada * rnd.gauss(rend, 0.03)
            subp = entrada * rnd.uniform(0.3, 0.38)
            horas = rnd.uniform(6.5, 8)
            inc = rnd.choices(["", "Cambio de sierra", "Atasco en descortezadora", "Parada eléctrica", "Falta de madera"],
                              [0.8, 0.07, 0.06, 0.04, 0.03])[0]
            if inc: horas -= rnd.uniform(0.5, 2.5)
            if rnd.random() < 0.004: salida = entrada * rnd.uniform(1.1, 1.4)  # rendimiento imposible
            prod.append([f"LT{d:%y%m%d}-{linea}-{turno}", d.isoformat(), linea, turno, rnd.choice(ESPECIES[esp][3]),
                         round(entrada, 2), round(salida, 2), round(subp, 2), round(horas, 2), inc])
write_csv(f"{OUT}/bronze/produccion_aserradero.csv",
          ["lote_id", "fecha", "linea", "turno", "especie", "m3_rollo_entrada", "m3_aserrado_salida",
           "m3_subproductos", "horas_maquina", "incidencia"], prod)

# ----------------------------------------------------------------- bronze: secaderos (JSONL, 15 min)
lotes_sec = [(r[1], r[0]) for r in prod if r[1] >= "2026-08-15"]
def lote_para(t):  # un lote aserrado en los 10 días anteriores al inicio del secado
    c = [l for f, l in lotes_sec if (t.date() - timedelta(days=10)).isoformat() <= f < t.date().isoformat()]
    return rnd.choice(c)
with open(f"{OUT}/bronze/lecturas_secaderos.jsonl", "w", encoding="utf-8") as f:
    for s in range(1, 5):
        t = datetime(2026, 9, 1); ciclo_ini = t; ciclo_h = rnd.uniform(96, 144); lote = lote_para(t)
        while t < datetime(2026, 11, 1):
            h = (t - ciclo_ini).total_seconds() / 3600
            if h > ciclo_h:
                ciclo_ini, ciclo_h, lote = t, rnd.uniform(96, 144), lote_para(t); h = 0
            frac = h / ciclo_h
            temp = 45 + 30 * min(1, frac * 3) + rnd.gauss(0, 1.2)
            hr = 85 - 55 * frac + rnd.gauss(0, 2)
            hm = 48 - 34 * frac ** 0.8 + rnd.gauss(0, 0.6)
            rec = {"secadero": f"SEC-{s:02d}", "lote": lote,
                   "ts": t.isoformat() if rnd.random() > 0.05 else int(t.timestamp() * 1000),  # a veces epoch ms
                   "temperatura_c": round(temp, 1), "humedad_relativa_pct": round(hr, 1),
                   "humedad_madera_pct": round(hm, 1)}
            g = rnd.random()
            if g < 0.004: rec["temperatura_c"] = -999.0          # fallo de sensor
            elif g < 0.008: rec["humedad_madera_pct"] = None
            elif g < 0.010: rec["firmware"] = "2.4.1"              # columna nueva a mitad (evolución de esquema)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            t += timedelta(minutes=15)

# ----------------------------------------------------------------- bronze: ventas ERP
ventas, ped = [], 0
POR_SECTOR = {"Carpintería": ["PR-TAB-25", "PR-TAB-50", "PR-LIS-CAS", "PR-TAR-CAR"],
              "Constructora": ["PR-VIG-EUC", "PR-ENC-PIN", "PR-TAB-50"],
              "Fabricante de muebles": ["PR-LIS-CAS", "PR-TAR-CAR", "PR-TAB-25"],
              "Distribuidor de madera": ["PR-TAB-25", "PR-TAB-50", "PR-VIG-EUC", "PR-ENC-PIN"],
              "Logística": ["PL-EUR", "PL-AMR", "PL-MED", "PL-ESP"],
              "Distribuidor de biomasa": ["PE-15", "PE-GRA", "BI-AST", "BI-SER", "BI-COR"]}
PROD = {p[0]: p for p in PRODUCTOS}
for d in dias(INICIO, FIN):
    if d.weekday() >= 5: continue
    inv = 1.5 if d.month in (10, 11, 12, 1, 2) else 0.7
    for _ in range(int(rnd.gauss(9, 2.5))):
        ped += 1; cli = rnd.choice(clientes)
        estado = rnd.choices(["Entregado", "ENTREGADO", "Pendiente", "Anulado", "anulado"], [0.8, 0.05, 0.08, 0.05, 0.02])[0]
        if d > FIN - timedelta(days=10): estado = "Pendiente"
        for ln in range(1, rnd.randint(1, 4) + 1):
            pid = rnd.choice(POR_SECTOR[cli[2]]); _, _, fam, ud, precio = PROD[pid]
            if ud == "ud": cant = rnd.choice([100, 200, 300, 500, 1000]) * (inv if pid.startswith("PE") else 1)
            elif ud == "t": cant = rnd.uniform(5, 25) * (inv if fam == "Biomasa" else 1)
            else: cant = rnd.uniform(2, 30)
            pu = precio * rnd.uniform(0.95, 1.05) * (1 + 0.03 * (d.year - 2025))
            udx = ud if rnd.random() > 0.05 else ud.upper() if ud != "m3" else rnd.choice(["m³", "M3"])
            ventas.append([f"PV{d:%y}-{ped:06d}", ln, d.strftime("%d/%m/%Y") if rnd.random() < 0.2 else d.isoformat(),
                           cli[0], pid, dec(cant, 2), udx, dec(pu, 2), rnd.choice([0, 0, 0, 2, 5, 8]), estado, cli[4]])
write_csv(f"{OUT}/bronze/ventas_erp.csv",
          ["pedido_id", "linea", "fecha_pedido", "cliente_id", "producto_id", "cantidad", "unidad",
           "precio_unitario_eur", "descuento_pct", "estado", "pais"], ventas)

print(f"proveedores={len(proveedores)} productos={len(PRODUCTOS)} clientes={len(clientes)}")
print(f"compras={len(compras)} lotes={len(prod)} ventas={len(ventas)}")
