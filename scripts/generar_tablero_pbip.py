"""Genera el tablero de Power BI como proyecto (.pbip) a partir de data/processed.

Uso (desde la carpeta banco-horizonte):
    py scripts/generar_tablero_pbip.py

Crea powerbi/Tablero_Banco_Horizonte.pbip con el modelo (tablas, relaciones,
medidas DAX), el tema y las 3 páginas del tablero. Se abre con Power BI Desktop
y se guarda como .pbix con Archivo -> Guardar como.
"""
import json
import shutil
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "data" / "processed"
SALIDA = RAIZ / "powerbi"
NOMBRE = "Tablero_Banco_Horizonte"
TEMA = RAIZ / "docs" / "tema_banco_horizonte.json"

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
V_VISUAL, V_PAGE, V_REPORT = "2.15.0", "2.1.0", "3.4.0"
M = "_Medidas"


def escribir(ruta: Path, contenido):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(contenido, str):
        contenido = json.dumps(contenido, ensure_ascii=False, indent=2)
    with open(ruta, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(contenido + "\n")


def gid():
    return str(uuid.uuid4())


# --------------------------------------------------------------------------
# Modelo semántico (model.bim)
# --------------------------------------------------------------------------
def m_csv(archivo, tipos):
    lista = ", ".join(f'{{"{c}", {t}}}' for c, t in tipos)
    return [
        "let",
        f'    Origen = Csv.Document(File.Contents(RutaDatos & "{archivo}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),",
        f'    Tipos = Table.TransformColumnTypes(Encabezados, {{{lista}}}, "en-US")',
        "in",
        "    Tipos",
    ]


M_TIPO = {"string": "type text", "dateTime": "type date", "double": "type number", "int64": "Int64.Type"}


def tabla_csv(nombre, columnas, formatos=None):
    formatos = formatos or {}
    cols = []
    for c, t in columnas:
        col = {"name": c, "dataType": t, "sourceColumn": c,
               "summarizeBy": "sum" if t in ("double", "int64") else "none"}
        if t == "dateTime":
            col["formatString"] = "yyyy-mm-dd"
        if c in formatos:
            col["formatString"] = formatos[c]
        cols.append(col)
    return {
        "name": nombre,
        "columns": cols,
        "partitions": [{
            "name": nombre, "mode": "import",
            "source": {"type": "m", "expression": m_csv(f"{nombre}.csv", [(c, M_TIPO[t]) for c, t in columnas])},
        }],
    }


S, D, F, I = "string", "dateTime", "double", "int64"
USD = r"\$#,0.00"
# Power BI agrega solo las unidades (mill.) en tarjetas y ejes: el formato no escala
MILL = "\\$#,0.00"
PCT = "0.0%"

mora = tabla_csv("pbi_mora_mensual", [
    ("mes", D), ("sucursal", S), ("producto", S), ("creditos", I), ("saldo", F), ("saldo_mora_30", F),
    ("saldo_mora_90", F), ("intereses", F), ("comisiones", F), ("provision_especifica", F)])
coloc = tabla_csv("pbi_colocacion_vs_meta", [
    ("mes", D), ("sucursal", S), ("producto", S), ("meta", F), ("colocacion", F)])
cartera = tabla_csv("pbi_cartera_corte", [
    ("id_credito", S), ("id_cliente", S), ("sucursal", S), ("producto", S), ("fecha_desembolso", D),
    ("politica", S), ("monto_aprobado", F), ("saldo_actual", F), ("dias_atraso", I), ("tramo_atraso", S),
    ("categoria_sbp", S), ("provision_especifica", F), ("relacion_cuota_ingreso", F), ("banda_cuota_ingreso", S),
    ("tipo_empleo", S), ("banda_antiguedad", S), ("banda_edad", S), ("atrasos_previos", S),
    ("puntaje_riesgo", F), ("nivel_riesgo", S)],
    {"saldo_actual": USD, "monto_aprobado": USD, "provision_especifica": USD,
     "relacion_cuota_ingreso": PCT, "puntaje_riesgo": "0.0"})
# Columnas de orden para que las bandas y categorías no salgan en orden alfabético
# (se calculan en Power Query: una columna DAX no puede ordenar a la columna de la que depende)
ORDENES = {
    "banda_cuota_ingreso": ("orden_banda", ["Hasta 30 %", "30–40 %", "Más de 40 %"]),
    "categoria_sbp": ("orden_sbp", ["Normal", "Mención especial", "Subnormal", "Dudoso", "Irrecuperable"]),
}
expr_m = cartera["partitions"][0]["source"]["expression"]
expr_m[-3] += ","
paso = "Tipos"
for col, (orden, valores) in ORDENES.items():
    lista = ", ".join(f'"{v}"' for v in valores)
    expr_m.insert(-2, f'    {orden} = Table.AddColumn({paso}, "{orden}", each List.PositionOf({{{lista}}}, [{col}]) + 1, Int64.Type),')
    paso = orden
    cartera["columns"].append({"name": orden, "dataType": "int64", "sourceColumn": orden,
                               "isHidden": True, "summarizeBy": "none"})
    next(c for c in cartera["columns"] if c["name"] == col)["sortByColumn"] = orden
expr_m[-3] = expr_m[-3].rstrip(",")  # el último paso antes de "in" no lleva coma
expr_m[-1] = f"    {paso}"
# En la tabla de clientes las columnas numéricas se muestran sin resumir
for c in cartera["columns"]:
    if c["name"] in ("relacion_cuota_ingreso", "puntaje_riesgo", "dias_atraso"):
        c["summarizeBy"] = "none"
proy = tabla_csv("pbi_proyeccion_mora", [
    ("mes", D), ("producto", S), ("tipo", S), ("saldo", F), ("mora_30", F), ("mora_90", F), ("provision", F)],
    {"mora_30": PCT, "mora_90": PCT})


def tabla_m(nombre, columnas, filas, oculta=False):
    cab = ", ".join(f'"{c}"' for c in columnas)
    cuerpo = ", ".join("{" + ", ".join(f'"{v}"' for v in fila) + "}" for fila in filas)
    t = {
        "name": nombre,
        "columns": [{"name": c, "dataType": "string", "sourceColumn": c, "summarizeBy": "none"} for c in columnas],
        "partitions": [{"name": nombre, "mode": "import",
                        "source": {"type": "m", "expression": [
                            f"let Origen = #table(type table [{', '.join(f'{c} = text' for c in columnas)}], {{{cuerpo}}}) in Origen"]}}],
    }
    if oculta:
        for c in t["columns"]:
            c["isHidden"] = True
    return t


sucursales = tabla_m("Sucursales", ["sucursal"], [["Panamá"], ["David"], ["Colón"]])
productos = tabla_m("Productos", ["producto"], [["Préstamo personal"], ["Tarjeta de crédito"]])

calendario = {
    "name": "Calendario",
    "columns": [
        {"type": "calculatedTableColumn", "name": "Date", "dataType": "dateTime", "isNameInferred": True,
         "sourceColumn": "[Date]", "formatString": "yyyy-mm-dd", "summarizeBy": "none"},
        {"type": "calculatedTableColumn", "name": "Año", "dataType": "int64", "isNameInferred": True,
         "sourceColumn": "[Año]", "summarizeBy": "none"},
        {"type": "calculatedTableColumn", "name": "Mes", "dataType": "string", "isNameInferred": True,
         "sourceColumn": "[Mes]", "sortByColumn": "OrdenMes", "summarizeBy": "none"},
        {"type": "calculatedTableColumn", "name": "OrdenMes", "dataType": "int64", "isNameInferred": True,
         "sourceColumn": "[OrdenMes]", "summarizeBy": "none", "isHidden": True},
    ],
    "partitions": [{"name": "Calendario", "mode": "import", "source": {"type": "calculated", "expression": [
        "ADDCOLUMNS (",
        "    CALENDAR ( DATE ( 2024, 12, 1 ), DATE ( 2027, 2, 28 ) ),",
        '    "Año", YEAR ( [Date] ),',
        '    "Mes", FORMAT ( [Date], "mmm-yy", "es-PA" ),',
        '    "OrdenMes", YEAR ( [Date] ) * 100 + MONTH ( [Date] )',
        ")"]}}],
}

MEDIDAS = [
    ("Saldo", "SUM ( pbi_mora_mensual[saldo] )", MILL),
    ("Saldo mora 30", "SUM ( pbi_mora_mensual[saldo_mora_30] )", MILL),
    ("% Mora 30", "DIVIDE ( [Saldo mora 30], [Saldo] )", PCT),
    ("% Mora 90", "DIVIDE ( SUM ( pbi_mora_mensual[saldo_mora_90] ), [Saldo] )", PCT),
    ("Provisión específica", "SUM ( pbi_mora_mensual[provision_especifica] )", MILL),
    ("Ingresos", "SUM ( pbi_mora_mensual[intereses] ) + SUM ( pbi_mora_mensual[comisiones] )", MILL),
    ("Saldo al corte", "VAR ultimo = CALCULATE ( MAX ( pbi_mora_mensual[mes] ), ALL ( Calendario ) )\n"
                       "RETURN CALCULATE ( [Saldo], pbi_mora_mensual[mes] = ultimo )", MILL),
    ("% Mora 30 al corte", "VAR ultimo = CALCULATE ( MAX ( pbi_mora_mensual[mes] ), ALL ( Calendario ) )\n"
                           "RETURN CALCULATE ( [% Mora 30], pbi_mora_mensual[mes] = ultimo )", PCT),
    ("% Mora 90 al corte", "VAR ultimo = CALCULATE ( MAX ( pbi_mora_mensual[mes] ), ALL ( Calendario ) )\n"
                           "RETURN CALCULATE ( [% Mora 90], pbi_mora_mensual[mes] = ultimo )", PCT),
    ("% Mora 30 hace 6 meses", "VAR ultimo = CALCULATE ( MAX ( pbi_mora_mensual[mes] ), ALL ( Calendario ) )\n"
                               "RETURN CALCULATE ( [% Mora 30], pbi_mora_mensual[mes] = EDATE ( ultimo, -6 ) )", PCT),
    ("Variación mora 30 (pp)", "( [% Mora 30 al corte] - [% Mora 30 hace 6 meses] ) * 100",
     '+0.00" pp";-0.00" pp"'),
    ("Colocación", "SUM ( pbi_colocacion_vs_meta[colocacion] )", MILL),
    ("Meta", "SUM ( pbi_colocacion_vs_meta[meta] )", MILL),
    ("% Cumplimiento", "DIVIDE ( [Colocación], [Meta] )", PCT),
    ("Créditos vigentes", "COUNTROWS ( pbi_cartera_corte )", "#,0"),
    ("% Créditos en mora 30", "DIVIDE (\n    CALCULATE ( COUNTROWS ( pbi_cartera_corte ), pbi_cartera_corte[dias_atraso] > 30 ),\n"
                              "    [Créditos vigentes]\n)", PCT),
    ("Saldo cartera", "SUM ( pbi_cartera_corte[saldo_actual] )", MILL),
    ("Créditos riesgo alto", 'CALCULATE ( COUNTROWS ( pbi_cartera_corte ), pbi_cartera_corte[nivel_riesgo] = "Alto" )', "#,0"),
    ("Saldo riesgo alto", 'CALCULATE ( SUM ( pbi_cartera_corte[saldo_actual] ), pbi_cartera_corte[nivel_riesgo] = "Alto" )', MILL),
    ("% Mora 30 proyectada", "DIVIDE ( SUMX ( pbi_proyeccion_mora, pbi_proyeccion_mora[saldo] * pbi_proyeccion_mora[mora_30] ),\n"
                             "    SUM ( pbi_proyeccion_mora[saldo] ) )", "0.00%"),
    ("Provisión proyectada", "SUM ( pbi_proyeccion_mora[provision] )", MILL),
]

medidas = tabla_m(M, ["x"], [], oculta=True)
medidas["columns"][0]["name"] = "x"
medidas["measures"] = [{"name": n, "expression": e.split("\n"), "formatString": f} for n, e, f in MEDIDAS]


def rel(desde, col, hacia, col_hacia):
    return {"name": gid(), "fromTable": desde, "fromColumn": col, "toTable": hacia, "toColumn": col_hacia}


relaciones = [
    rel("pbi_mora_mensual", "mes", "Calendario", "Date"),
    rel("pbi_colocacion_vs_meta", "mes", "Calendario", "Date"),
    rel("pbi_proyeccion_mora", "mes", "Calendario", "Date"),
    rel("pbi_mora_mensual", "sucursal", "Sucursales", "sucursal"),
    rel("pbi_colocacion_vs_meta", "sucursal", "Sucursales", "sucursal"),
    rel("pbi_cartera_corte", "sucursal", "Sucursales", "sucursal"),
    rel("pbi_mora_mensual", "producto", "Productos", "producto"),
    rel("pbi_colocacion_vs_meta", "producto", "Productos", "producto"),
    rel("pbi_cartera_corte", "producto", "Productos", "producto"),
    rel("pbi_proyeccion_mora", "producto", "Productos", "producto"),
]

ruta_m = str(DATOS) + "\\"
modelo = {
    "compatibilityLevel": 1567,
    "model": {
        "culture": "en-US",
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "sourceQueryCulture": "es-PA",
        "tables": [mora, coloc, cartera, proy, sucursales, productos, calendario, medidas],
        "relationships": relaciones,
        "expressions": [{
            "name": "RutaDatos", "kind": "m",
            "expression": f'"{ruta_m}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        }],
        "annotations": [{"name": "PBI_ProTooling", "value": '["DevMode"]'}],
    },
}

# --------------------------------------------------------------------------
# Informe (formato PBIR)
# --------------------------------------------------------------------------
def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def medida(nombre):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": nombre}}


def columna(tabla, nombre):
    return {"Column": {"Expression": {"SourceRef": {"Entity": tabla}}, "Property": nombre}}


def suma(tabla, nombre):
    return {"Aggregation": {"Expression": columna(tabla, nombre), "Function": 0}}


def proyeccion(campo, nombre=None):
    if "Measure" in campo:
        ent, prop = M, campo["Measure"]["Property"]
        ref = f"{ent}.{prop}"
    elif "Column" in campo:
        ent, prop = campo["Column"]["Expression"]["SourceRef"]["Entity"], campo["Column"]["Property"]
        ref = f"{ent}.{prop}"
    else:
        c = campo["Aggregation"]["Expression"]["Column"]
        prop = c["Property"]
        ref = f"Sum({c['Expression']['SourceRef']['Entity']}.{prop})"
    p = {"field": campo, "queryRef": ref, "nativeQueryRef": nombre or prop}
    if nombre:
        p["displayName"] = nombre
    return p


def titulo(texto):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{texto}'")}}]}


class Pagina:
    def __init__(self, nombre, titulo_pagina):
        self.nombre, self.titulo, self.visuales = nombre, titulo_pagina, []

    def add(self, tipo, x, y, w, h, roles=None, objetos=None, contenedor=None, filtros=None, orden=None):
        n = f"{self.nombre}_v{len(self.visuales) + 1:02d}"
        visual = {"visualType": tipo}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": [proyeccion(*c) if isinstance(c, tuple) else proyeccion(c)
                                                                  for c in cs]} for r, cs in roles.items()}}
            if orden:
                visual["query"]["sortDefinition"] = {"sort": [orden], "isDefaultSort": False}
        if objetos:
            visual["objects"] = objetos
        if contenedor:
            visual["visualContainerObjects"] = contenedor
        visual["drillFilterOtherVisuals"] = True
        v = {"$schema": f"{SCHEMA}/visualContainer/{V_VISUAL}/schema.json", "name": n,
             "position": {"x": x, "y": y, "z": len(self.visuales) * 1000, "width": w, "height": h,
                          "tabOrder": len(self.visuales) * 1000},
             "visual": visual}
        if filtros:
            v["filterConfig"] = {"filters": filtros}
        self.visuales.append(v)

    def encabezado(self, subtitulo):
        self.add("textbox", 20, 8, 760, 64, objetos={"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": self.titulo, "textStyle": {"fontWeight": "bold", "fontSize": "20pt", "color": "#1F4E79"}}]},
            {"textRuns": [{"value": subtitulo, "textStyle": {"fontSize": "10pt", "color": "#666666"}}]},
        ]}}]})
        self.add("slicer", 800, 8, 225, 64, {"Values": [columna("Sucursales", "sucursal")]},
                 objetos={"data": [{"properties": {"mode": lit("'Dropdown'")}}]})
        self.add("slicer", 1035, 8, 225, 64, {"Values": [columna("Productos", "producto")]},
                 objetos={"data": [{"properties": {"mode": lit("'Dropdown'")}}]})

    def tarjeta(self, x, y, w, h, nombre, etiqueta):
        self.add("card", x, y, w, h, {"Values": [(medida(nombre), etiqueta)]},
                 objetos={"categoryLabels": [{"properties": {"show": lit("true")}}]},
                 contenedor={"border": [{"properties": {"show": lit("true"), "color": {"solid": {"color": lit("'#D9D9D9'")}},
                                                         "radius": lit("6D")}}]})


paginas = []

p1 = Pagina("resumen", "Resumen ejecutivo")
p1.encabezado("Cartera de préstamos personales y tarjetas · corte nov-2026")
kpis = [("Saldo al corte", "Saldo de cartera"), ("% Mora 30 al corte", "Mora > 30 días"),
        ("% Mora 90 al corte", "Mora > 90 días"), ("Variación mora 30 (pp)", "Variación mora 30 (6 meses)"),
        ("% Cumplimiento", "Cumplimiento de meta")]
for i, (n, e) in enumerate(kpis):
    p1.tarjeta(20 + i * 250, 85, 240, 110, n, e)
p1.add("lineChart", 20, 210, 760, 490,
       {"Category": [columna("Calendario", "Mes")], "Y": [medida("% Mora 30")], "Series": [columna("Productos", "producto")]},
       contenedor=titulo("Mora > 30 días por producto"))
p1.add("clusteredColumnChart", 790, 210, 470, 490,
       {"Category": [columna("Sucursales", "sucursal")], "Y": [medida("Colocación"), medida("Meta")]},
       contenedor=titulo("Colocación vs. meta por sucursal (dic-24 a nov-26)"))
paginas.append(p1)

p2 = Pagina("riesgo", "Riesgo de la cartera")
p2.encabezado("Dónde se concentra la mora y hacia dónde va")
mat_fmt = {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
    "Input": medida("% Mora 30 al corte"),
    "FillRule": {"linearGradient2": {
        "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}},
        "max": {"color": {"Literal": {"Value": "'#E8796B'"}}},
        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{M}.% Mora 30 al corte"}}]}
p2.add("pivotTable", 20, 85, 410, 300,
       {"Rows": [columna("Sucursales", "sucursal")], "Columns": [columna("Productos", "producto")],
        "Values": [(medida("% Mora 30 al corte"), "Mora > 30 días")]},
       objetos=mat_fmt, contenedor=titulo("Mora > 30 días al corte: sucursal × producto"))
p2.add("clusteredBarChart", 440, 85, 820, 300,
       {"Category": [columna("pbi_cartera_corte", "banda_cuota_ingreso")], "Y": [medida("% Créditos en mora 30")],
        "Series": [columna("pbi_cartera_corte", "producto")]},
       contenedor=titulo("Créditos en mora > 30 días según cuota/ingreso (sobreendeudamiento)"))
p2.add("barChart", 20, 395, 410, 305,
       {"Category": [columna("pbi_cartera_corte", "categoria_sbp")], "Y": [(medida("Saldo cartera"), "Saldo")]},
       contenedor=titulo("Saldo por categoría de riesgo SBP"))
p2.add("lineChart", 440, 395, 820, 305,
       {"Category": [columna("pbi_proyeccion_mora", "mes")], "Y": [medida("% Mora 30 proyectada")],
        "Series": [columna("pbi_proyeccion_mora", "producto")]},
       contenedor=titulo("Proyección de mora > 30 días (nov-26 real; dic-26 a feb-27 proyectado)"))
paginas.append(p2)

p3 = Pagina("clientes", "Clientes en riesgo")
p3.encabezado("Lista para cobranza preventiva · modelo de regresión logística (AUC 0.72)")
p3.tarjeta(20, 85, 300, 110, "Créditos riesgo alto", "Créditos de riesgo alto")
p3.tarjeta(330, 85, 300, 110, "Saldo riesgo alto", "Saldo de riesgo alto")
p3.add("slicer", 640, 85, 620, 110, {"Values": [columna("pbi_cartera_corte", "politica")]},
       contenedor=titulo("Política de originación"))
filtro_alto = [{
    "name": "filtro_riesgo_alto",
    "field": columna("pbi_cartera_corte", "nivel_riesgo"),
    "type": "Categorical",
    "filter": {"Version": 2,
               "From": [{"Name": "p", "Entity": "pbi_cartera_corte", "Type": 0}],
               "Where": [{"Condition": {"In": {
                   "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "p"}}, "Property": "nivel_riesgo"}}],
                   "Values": [[{"Literal": {"Value": "'Alto'"}}]]}}}]},
}]
cols_tabla = [
    (columna("pbi_cartera_corte", "id_cliente"), "Cliente"),
    (columna("pbi_cartera_corte", "id_credito"), "Crédito"),
    (columna("pbi_cartera_corte", "sucursal"), "Sucursal"),
    (columna("pbi_cartera_corte", "producto"), "Producto"),
    (suma("pbi_cartera_corte", "saldo_actual"), "Saldo"),
    (columna("pbi_cartera_corte", "relacion_cuota_ingreso"), "Cuota/ingreso"),
    (columna("pbi_cartera_corte", "dias_atraso"), "Días de atraso"),
    (columna("pbi_cartera_corte", "puntaje_riesgo"), "Puntaje de riesgo"),
]
p3.add("tableEx", 20, 205, 1240, 495, {"Values": cols_tabla}, filtros=filtro_alto,
       orden={"field": columna("pbi_cartera_corte", "puntaje_riesgo"), "direction": "Descending"},
       contenedor=titulo("Créditos de riesgo alto, ordenados por puntaje"))
paginas.append(p3)


def generar():
    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    rep = SALIDA / f"{NOMBRE}.Report"
    sm = SALIDA / f"{NOMBRE}.SemanticModel"

    escribir(SALIDA / f"{NOMBRE}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NOMBRE}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    escribir(SALIDA / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf")

    for carpeta, tipo in ((rep, "Report"), (sm, "SemanticModel")):
        escribir(carpeta / ".platform", {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": tipo, "displayName": NOMBRE},
            "config": {"version": "2.0", "logicalId": gid()}})

    escribir(sm / "definition.pbism", {"version": "1.0", "settings": {}})
    escribir(sm / "model.bim", modelo)

    escribir(rep / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NOMBRE}.SemanticModel"}}})
    d = rep / "definition"
    escribir(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    nombre_tema = "tema_banco_horizonte.json"
    escribir(rep / "StaticResources" / "RegisteredResources" / nombre_tema, TEMA.read_text(encoding="utf-8").strip())
    version_tema = {"visual": V_VISUAL, "page": V_PAGE, "report": V_REPORT}
    escribir(d / "report.json", {
        "$schema": f"{SCHEMA}/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {"name": nombre_tema, "reportVersionAtImport": version_tema,
                                            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": nombre_tema, "path": nombre_tema, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})
    escribir(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.1.0/schema.json",
                                          "pageOrder": [p.nombre for p in paginas], "activePageName": paginas[0].nombre})
    for p in paginas:
        escribir(d / "pages" / p.nombre / "page.json", {
            "$schema": f"{SCHEMA}/page/{V_PAGE}/schema.json", "name": p.nombre, "displayName": p.titulo,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in p.visuales:
            escribir(d / "pages" / p.nombre / "visuals" / v["name"] / "visual.json", v)
    print(f"Proyecto generado en {SALIDA / (NOMBRE + '.pbip')}")


if __name__ == "__main__":
    generar()
