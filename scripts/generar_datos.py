"""
Generador de datos simulados - Banco Horizonte (Caso 1: Banca)
Proyecto final - Fundamentos de Ciencia de Datos - ULATINA

Crea datos ficticios pero realistas para un banco con sucursales en
Panamá, David y Colón. Los parámetros se calibraron con cifras públicas
(ver docs/supuestos.md). Todo es reproducible gracias a la semilla fija.

Salidas (carpeta data/raw):
  - ventas_panama.csv   -> ventas de la sucursal Panamá (formato "limpio")
  - ventas_david.csv    -> ventas de David (separador ;, fechas dd/mm/aaaa, montos con $)
  - ventas_colon.csv    -> ventas de Colón (codificación latin-1, códigos de producto)
  - metas_colocacion.xlsx -> metas mensuales de colocación (Planificación)
  - banco_horizonte.db  -> base SQLite del core bancario:
                           clientes, creditos (foto al corte) y saldos_mensuales

Uso:  python scripts/generar_datos.py
"""
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

SEMILLA = 2026
rng = np.random.default_rng(SEMILLA)

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------
# 1. Parámetros generales
# ------------------------------------------------------------------
# Se simula desde 2022 para que la cartera ya exista al inicio del análisis,
# pero solo se exportan los 24 meses de la ventana (dic-2024 a nov-2026).
MESES_SIM = pd.period_range("2022-01", "2026-11", freq="M")
MESES = pd.period_range("2024-12", "2026-11", freq="M")   # ventana de análisis
T = len(MESES_SIM)
W = MESES_SIM.get_loc(MESES[0])                            # índice de dic-2024
FECHA_CORTE = pd.Timestamp("2026-11-30")
INICIO_POLITICA_FLEXIBLE = pd.Period("2026-03", freq="M")
T_FLEX = MESES_SIM.get_loc(INICIO_POLITICA_FLEXIBLE)

SUCURSALES = ["Panamá", "David", "Colón"]
PP, TDC, AH = "Préstamo personal", "Tarjeta de crédito", "Cuenta de ahorro"

# Operaciones nuevas por mes al inicio (diciembre 2024)
BASE_OPERACIONES = {
    "Panamá": {PP: 110, TDC: 140, AH: 160},
    "David":  {PP: 50,  TDC: 60,  AH: 80},
    "Colón":  {PP: 40,  TDC: 55,  AH: 60},
}
CRECIMIENTO_MENSUAL = 0.006          # demanda orgánica (~7 % anual)
IMPULSO_FLEXIBLE = 1.14              # +14 % de colocación con la política flexible

# Proporción de créditos aprobados con relación cuota/ingreso > 40 %
# Antes de junio 2026 solo eran excepciones; luego la política se relajó
EXCEPCIONES_NORMAL = 0.04
EXCEPCIONES_FLEXIBLE = {"Panamá": 0.24, "David": 0.12, "Colón": 0.34}

INGRESO_MEDIANO = {"Panamá": 1600, "David": 1250, "Colón": 1150}  # USD mensuales

# Interceptos del puntaje de riesgo mensual (calibrados para que la mora
# quede cerca de las cifras públicas de 2026: ver docs/supuestos.md)
B0_PP, B0_TDC = -4.8, -3.95

# ------------------------------------------------------------------
# 2. Clientes existentes (cartera histórica del banco)
# ------------------------------------------------------------------
def crear_clientes(n, sucursal, fecha_min, fecha_max):
    dias = (fecha_max - fecha_min).days
    alta = fecha_min + pd.to_timedelta(rng.integers(0, max(dias, 1), n), unit="D")
    return pd.DataFrame({
        "sucursal": sucursal,
        "fecha_alta": alta,
        "fecha_nacimiento": FECHA_CORTE - pd.to_timedelta(
            (rng.uniform(23.5, 70, n) * 365.25).astype(int), unit="D"),
        "ingreso_mensual": np.round(
            rng.lognormal(np.log(INGRESO_MEDIANO[sucursal]), 0.45, n), 2),
        "tipo_empleo": rng.choice(
            ["Asalariado privado", "Sector público", "Independiente"],
            n, p=[0.55, 0.25, 0.20]),
        "riesgo_latente": rng.normal(0, 0.55, n),  # no se exporta
    })


clientes = []
for s in SUCURSALES:
    n_legado = {"Panamá": 4200, "David": 1900, "Colón": 1500}[s]
    clientes.append(crear_clientes(n_legado, s, pd.Timestamp("2010-01-01"),
                                   pd.Timestamp("2024-11-30")))
clientes = pd.concat(clientes, ignore_index=True)

# ------------------------------------------------------------------
# 3. Operaciones nuevas (ventas) mes a mes
# ------------------------------------------------------------------
def cuota_anualidad(monto, tasa_anual, plazo):
    i = tasa_anual / 12
    return monto * i / (1 - (1 + i) ** (-plazo))


ops = []
for t, mes in enumerate(MESES_SIM):
    flexible = t >= T_FLEX
    for s in SUCURSALES:
        for prod, base in BASE_OPERACIONES[s].items():
            if t < W and prod == AH:
                continue  # las cuentas de ahorro antiguas no hacen falta
            estacional = 1.25 if (mes.month == 12 and prod == TDC) else 1.0
            impulso = IMPULSO_FLEXIBLE if (flexible and prod != AH) else 1.0
            n = rng.poisson(base * (1 + CRECIMIENTO_MENSUAL) ** (t - W) * estacional * impulso)
            if n == 0:
                continue
            dias_mes = mes.days_in_month
            fechas = mes.start_time + pd.to_timedelta(rng.integers(0, dias_mes, n), unit="D")

            # Cliente nuevo o existente (con la política flexible entran más clientes nuevos)
            p_nuevo = 0.50 if (flexible and prod != AH) else 0.38
            es_nuevo = rng.random(n) < p_nuevo
            id_cli = np.empty(n, dtype=int)
            nuevos = crear_clientes(int(es_nuevo.sum()), s, mes.start_time, mes.start_time)
            if len(nuevos):
                nuevos["fecha_alta"] = fechas[es_nuevo]
                inicio = len(clientes)
                clientes = pd.concat([clientes, nuevos], ignore_index=True)
                id_cli[es_nuevo] = np.arange(inicio, inicio + len(nuevos))
            pool = clientes.index[(clientes["sucursal"] == s) &
                                  (clientes["fecha_alta"] < mes.start_time)].to_numpy()
            id_cli[~es_nuevo] = rng.choice(pool, (~es_nuevo).sum())

            ops.append(pd.DataFrame({
                "t": t, "fecha": fechas, "sucursal": s, "producto": prod,
                "idx_cliente": id_cli, "flexible": flexible,
            }))

ops = pd.concat(ops, ignore_index=True).sort_values("fecha").reset_index(drop=True)
ops["id_operacion"] = [f"OP{100000 + i}" for i in range(len(ops))]
clientes["id_cliente"] = [f"CL{50000 + i}" for i in range(len(clientes))]
ops = ops.merge(clientes[["id_cliente", "fecha_alta", "fecha_nacimiento", "ingreso_mensual",
                          "tipo_empleo", "riesgo_latente"]],
                left_on="idx_cliente", right_index=True, how="left")

# Atributos financieros de cada operación
n = len(ops)
es_pp = (ops["producto"] == PP).to_numpy()
es_tdc = (ops["producto"] == TDC).to_numpy()
es_ah = (ops["producto"] == AH).to_numpy()
flex = ops["flexible"].to_numpy()

monto = np.where(es_pp, rng.lognormal(np.log(8000), 0.55, n),
         np.where(es_tdc, rng.lognormal(np.log(2500), 0.6, n),
                  rng.lognormal(np.log(400), 0.9, n)))
monto = np.where(es_pp, np.clip(monto, 1500, 40000), monto)
monto = np.where(es_tdc, np.clip(np.round(monto, -2), 500, 15000), monto)
monto = np.where(es_ah, np.clip(monto, 25, 20000), monto)
ops["monto"] = np.round(monto, 2)

ops["plazo_meses"] = np.where(es_pp, rng.choice([24, 36, 48, 60, 72, 84], n,
                              p=[0.08, 0.17, 0.2, 0.25, 0.15, 0.15]), np.nan)
ops["tasa_anual"] = np.where(es_pp, rng.uniform(0.085, 0.14, n),
                     np.where(es_tdc, rng.uniform(0.18, 0.26, n), rng.uniform(0.005, 0.02, n)))
ops["tasa_anual"] = ops["tasa_anual"].round(4)

# Historial de atrasos en el sistema (APC) en los 12 meses previos
lam = np.where(flex, 0.45, 0.28)
ops["atrasos_previos_12m"] = np.minimum(rng.poisson(lam), 6)

# Relación cuota/ingreso total al aprobar (incluye deudas en otros bancos)
excep = np.where(flex, ops["sucursal"].map(EXCEPCIONES_FLEXIBLE).to_numpy(), EXCEPCIONES_NORMAL)
es_excepcion = rng.random(n) < excep
dti = np.where(es_excepcion, rng.uniform(0.405, 0.55, n), 0.08 + 0.32 * rng.beta(2.6, 2.0, n))
ops["relacion_cuota_ingreso"] = np.where(es_ah, np.nan, np.round(dti, 3))

ops["antiguedad_cliente_meses"] = ((ops["fecha"] - ops["fecha_alta"]).dt.days // 30).clip(lower=0)
ops["edad_al_desembolso"] = ((ops["fecha"] - ops["fecha_nacimiento"]).dt.days // 365).astype(int)

# ------------------------------------------------------------------
# 4. Simulación del comportamiento de pago mes a mes (créditos)
# ------------------------------------------------------------------
cred = ops[~es_ah].reset_index(drop=True).copy()
m = len(cred)
c_pp = (cred["producto"] == PP).to_numpy()
t0 = cred["t"].to_numpy()
monto_c = cred["monto"].to_numpy()
tasa_c = cred["tasa_anual"].to_numpy()
plazo_c = np.nan_to_num(cred["plazo_meses"].to_numpy(), nan=1).astype(int)
dti_c = cred["relacion_cuota_ingreso"].to_numpy()

# Puntaje de riesgo (supuestos documentados en docs/supuestos.md)
z_base = (np.where(c_pp, B0_PP, B0_TDC)
          + 7.0 * (dti_c - 0.30)
          + 0.40 * np.minimum(cred["atrasos_previos_12m"].to_numpy(), 3)
          + 0.35 * (cred["tipo_empleo"].to_numpy() == "Independiente")
          - 0.20 * (cred["tipo_empleo"].to_numpy() == "Sector público")
          + 0.30 * (cred["edad_al_desembolso"].to_numpy() < 26)
          + 0.35 * (cred["antiguedad_cliente_meses"].to_numpy() < 6)
          - 0.25 * np.log(cred["ingreso_mensual"].to_numpy() / 1000)
          + cred["riesgo_latente"].to_numpy())

# Presión de sobreendeudamiento en el sistema durante 2026 (sube poco a poco)
T_2026 = MESES_SIM.get_loc(pd.Period("2026-01", freq="M"))


def factor_macro(t):
    return 0.0 if t < T_2026 else 0.035 * (t - T_2026 + 1)   # enero 2026 en adelante

CURA = np.array([0, 0.45, 0.30, 0.16, 0.08, 0.04, 0.03, 0.02] + [0.01] * 10)
QUEDA = 0.10

d = np.full(m, -1)            # tramo de atraso (-1 = aún no desembolsado)
d_max = np.zeros(m, dtype=int)
k = np.zeros(m, dtype=int)    # cuotas pagadas (préstamos)
activo = np.zeros(m, dtype=bool)
estado_final = np.array(["Vigente"] * m, dtype=object)
util = np.clip(rng.beta(2.2, 2.0, m), 0.05, 0.95)
saldo = np.zeros(m)
registros = []


def saldo_prestamo(monto, tasa, plazo, pagadas):
    i = tasa / 12
    pagadas = np.minimum(pagadas, plazo)
    return monto * ((1 + i) ** plazo - (1 + i) ** pagadas) / ((1 + i) ** plazo - 1)


for t in range(T):
    nuevos = t0 == t
    viejos = activo & (t0 < t)

    # Transiciones de créditos que ya estaban en libros
    u = rng.random(m)
    al_dia = viejos & (d == 0)
    prob_atraso = 1 / (1 + np.exp(-(z_base + factor_macro(t))))
    cae = al_dia & (u < prob_atraso)
    paga = al_dia & ~cae
    d[cae] = 1
    k[paga & c_pp] += 1

    atrasado = viejos & (d >= 1) & ~cae
    dd = np.clip(d, 0, len(CURA) - 1)
    cura = atrasado & (u < CURA[dd])
    queda = atrasado & ~cura & (u < CURA[dd] + QUEDA)
    avanza = atrasado & ~cura & ~queda
    d[cura] = 0
    k[cura & c_pp] = (t - t0[cura & c_pp])
    d[avanza] += 1

    # Cancelaciones (préstamo pagado o prepagado) y castigos
    prepago = paga & c_pp & (rng.random(m) < 0.008)
    pagado = paga & c_pp & (k >= plazo_c)
    cancelado = prepago | pagado
    castigo = viejos & (d >= 12)
    activo[cancelado | castigo] = False
    estado_final[cancelado] = "Cancelado"
    estado_final[castigo] = "Castigado"

    # Altas del mes
    activo[nuevos] = True
    d[nuevos] = 0
    d_max = np.where(activo, np.maximum(d_max, d), d_max)

    # Saldos
    s_pp = saldo_prestamo(monto_c, tasa_c, plazo_c, k)
    util_mes = np.clip(util + rng.normal(0, 0.06, m), 0.02, 1.0)
    s_tdc = np.where(d <= 0, monto_c * util_mes, np.minimum(saldo * 1.025, monto_c * 1.15))
    s_tdc = np.where(nuevos, monto_c * util_mes * 0.6, s_tdc)
    saldo = np.where(activo, np.where(c_pp, s_pp, s_tdc), 0.0)

    dias = np.where(d <= 0, 0, (d - 1) * 30 + rng.integers(1, 31, m))
    interes = np.where(d <= 3, saldo * tasa_c / 12, 0.0)
    comision = np.where(c_pp, np.where(nuevos, 0.015 * monto_c, 0.0),
                        np.where(d == 0, 0.003 * monto_c, 0.0))

    if t < W:
        continue  # meses previos a la ventana: se simulan pero no se exportan
    idx = np.flatnonzero(activo)
    registros.append(pd.DataFrame({
        "id_credito": cred["id_operacion"].to_numpy()[idx],
        "mes": str(MESES_SIM[t]),
        "saldo": np.round(saldo[idx], 2),
        "dias_atraso": dias[idx],
        "interes_devengado": np.round(interes[idx], 2),
        "comisiones": np.round(comision[idx], 2),
    }))

saldos_mensuales = pd.concat(registros, ignore_index=True)

# Foto de la cartera al corte (30-nov-2026)
ultimo = saldos_mensuales[saldos_mensuales["mes"] == str(MESES[-1])].set_index("id_credito")
cred["saldo_actual"] = cred["id_operacion"].map(ultimo["saldo"]).fillna(0.0)
cred["dias_atraso"] = cred["id_operacion"].map(ultimo["dias_atraso"]).fillna(0).astype(int)
cred["max_tramo_atraso"] = d_max
estado = np.where(activo, "Vigente", estado_final)
cred["estado"] = estado
cred["peor_atraso_dias"] = np.where(d_max <= 0, 0, (d_max - 1) * 30 + 30)

# ------------------------------------------------------------------
# 5. Exportar: base SQLite del core bancario
# ------------------------------------------------------------------
# Solo se exportan créditos con saldo en algún mes de la ventana
en_ventana = cred["id_operacion"].isin(saldos_mensuales["id_credito"].unique())
cred = cred[en_ventana].reset_index(drop=True)
ops = ops[(ops["t"] >= W) | ops["id_operacion"].isin(cred["id_operacion"])]

clientes_out = clientes[clientes.index.isin(ops["idx_cliente"])].copy()
clientes_out = clientes_out[["id_cliente", "sucursal", "fecha_alta", "fecha_nacimiento",
                             "ingreso_mensual", "tipo_empleo"]]
clientes_out["fecha_alta"] = clientes_out["fecha_alta"].dt.strftime("%Y-%m-%d")
clientes_out["fecha_nacimiento"] = clientes_out["fecha_nacimiento"].dt.strftime("%Y-%m-%d")

creditos_out = cred[["id_operacion", "id_cliente", "sucursal", "producto", "fecha",
                     "monto", "tasa_anual", "plazo_meses", "relacion_cuota_ingreso",
                     "atrasos_previos_12m", "saldo_actual", "dias_atraso", "estado",
                     "peor_atraso_dias"]].rename(columns={
                         "id_operacion": "id_credito", "fecha": "fecha_desembolso",
                         "monto": "monto_aprobado"})
creditos_out["fecha_desembolso"] = creditos_out["fecha_desembolso"].dt.strftime("%Y-%m-%d")

db = RAW / "banco_horizonte.db"
if db.exists():
    db.unlink()
with sqlite3.connect(db) as con:
    clientes_out.to_sql("clientes", con, index=False)
    creditos_out.to_sql("creditos", con, index=False)
    saldos_mensuales.to_sql("saldos_mensuales", con, index=False)
    con.execute("CREATE INDEX ix_saldos_credito ON saldos_mensuales(id_credito)")
    con.execute("CREATE INDEX ix_saldos_mes ON saldos_mensuales(mes)")

# ------------------------------------------------------------------
# 6. Exportar: archivos de ventas por sucursal (cada uno con su formato)
# ------------------------------------------------------------------
ventas = ops.loc[ops["t"] >= W,
                 ["id_operacion", "id_cliente", "fecha", "sucursal", "producto", "monto"]].copy()


def ensuciar(df, p_dup, p_vacio):
    """Agrega duplicados y montos vacíos, como pasa en archivos reales."""
    df = df.copy()
    vacios = rng.random(len(df)) < p_vacio
    df.loc[vacios, "monto"] = np.nan
    dups = df.sample(frac=p_dup, random_state=SEMILLA)
    return pd.concat([df, dups]).sort_values("fecha").reset_index(drop=True)


# Panamá: formato ordenado (coma, fecha ISO)
pa = ensuciar(ventas[ventas["sucursal"] == "Panamá"], 0.010, 0.003)
pa["fecha"] = pa["fecha"].dt.strftime("%Y-%m-%d")
pa.drop(columns="sucursal").to_csv(RAW / "ventas_panama.csv", index=False,
                                   lineterminator="\r\n", encoding="utf-8")

# David: punto y coma, fecha dd/mm/aaaa, montos como texto "$1,234.50", nombres en mayúscula
da = ensuciar(ventas[ventas["sucursal"] == "David"], 0.015, 0.004)
da = pd.DataFrame({
    "Operacion": da["id_operacion"],
    "Cliente": da["id_cliente"],
    "Fecha": da["fecha"].dt.strftime("%d/%m/%Y"),
    "Tipo_Producto": da["producto"].map({PP: "PRESTAMO PERSONAL ", TDC: "TARJETA CREDITO",
                                         AH: "AHORRO"}),
    "Monto_USD": da["monto"].map(lambda x: "" if pd.isna(x) else f"${x:,.2f}"),
})
da.to_csv(RAW / "ventas_david.csv", index=False, sep=";", lineterminator="\r\n",
          encoding="utf-8")

# Colón: codificación latin-1, códigos de producto, columnas en mayúscula
co = ensuciar(ventas[ventas["sucursal"] == "Colón"], 0.012, 0.005)
co = pd.DataFrame({
    "NUM_OPERACIÓN": co["id_operacion"],
    "CÓDIGO_CLIENTE": co["id_cliente"],
    "FECHA_DESEMBOLSO": co["fecha"].dt.strftime("%Y-%m-%d"),
    "PRODUCTO": co["producto"].map({PP: "PP", TDC: "TDC", AH: "AH"}),
    "MONTO": co["monto"],
})
co.to_csv(RAW / "ventas_colon.csv", index=False, lineterminator="\r\n", encoding="latin-1")

# ------------------------------------------------------------------
# 7. Exportar: metas de colocación (Excel de Planificación)
# ------------------------------------------------------------------
# La meta crece 2 % mensual, más rápido que la demanda (~0.6 %): esa presión
# explica por qué se relajó la política en junio 2026.
inicio = cred[(cred["t"] >= W) & (cred["t"] <= W + 2)]
base_meta = inicio.groupby(["sucursal", "producto"])["monto"].sum() / 3 * 1.03
filas = []
for t, mes in enumerate(MESES):
    for (s, p), b in base_meta.items():
        filas.append({"Mes": mes.start_time, "Sucursal": s, "Producto": p,
                      "Meta_Colocacion_USD": round(b * 1.02 ** t, -2)})
metas = pd.DataFrame(filas)
with pd.ExcelWriter(RAW / "metas_colocacion.xlsx", engine="openpyxl") as xl:
    metas.to_excel(xl, sheet_name="Metas", index=False)

print("Datos generados en", RAW)
print(f"  Operaciones (ventas): {len(ops):,}  |  Créditos: {len(cred):,}  |  "
      f"Clientes: {len(clientes_out):,}  |  Registros mensuales: {len(saldos_mensuales):,}")
