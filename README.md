# Banco Horizonte · Morosidad y rentabilidad de la cartera de crédito

Proyecto final de **Fundamentos de Ciencia de Datos** (Maestría en Big Data y Ciencia de Datos, Universidad Latina de Panamá), **Caso 1: Banca**.
Autor: Roboan Heli González Vejerano.

**Pregunta central:** ¿qué productos, sucursales y perfiles de clientes generan más rentabilidad y más riesgo de impago, y qué decisiones de colocación, cobranza y provisiones debe tomar la gerencia el próximo trimestre?

> Banco Horizonte es una empresa hipotética. Los datos son simulados y calibrados con cifras públicas de la Superintendencia de Bancos de Panamá y de APC Experian (ver `docs/supuestos.md`).

## Resultados principales (corte: 30-nov-2026)

| Indicador | Valor |
|---|---|
| Mora > 30 días | 5.33 % (4.11 % en mayo 2026) |
| Mora > 90 días | 3.20 % (2.76 % en mayo 2026) |
| Mora > 30 días en tarjetas de Colón | 10.3 % |
| Mora con cuota/ingreso > 40 % frente a ≤ 30 % | 12.7 % frente a 4.5 % |
| Modelo de mora temprana (regresión logística) | AUC 0.72; el 20 % de mayor puntaje concentra el 46 % de la mora |
| Provisión específica adicional proyectada a feb-2027 | USD 438 mil |

**Recomendación:** restablecer el tope de 40 % en la relación cuota/ingreso (empezando por Colón y tarjetas), recalibrar las metas de colocación, hacer cobranza preventiva sobre 2,030 créditos de riesgo alto y reservar al menos USD 438 mil adicionales en provisiones.

## Herramientas por etapa

| Etapa | Herramienta | Uso |
|---|---|---|
| Obtener | SQL (SQLite), Pandas | Consultas al core bancario; lectura de CSV y Excel |
| Preparar | Pandas, NumPy | Estandarizar, unir (`pd.concat`), limpiar, validar y calcular indicadores |
| Visualizar | Matplotlib, Seaborn, Power BI | Gráficos del análisis y tablero ejecutivo |
| Modelar | Scikit-learn | Regresión logística y árbol de decisión (mora temprana); regresión lineal (colocación) |
| Compartir | Jupyter, Git/GitHub | Cuaderno reproducible y repositorio versionado |

## Estructura

```
banco-horizonte/
├── data/
│   ├── raw/                 # Datos de origen: 3 CSV de sucursales, Excel de metas, base SQLite
│   └── processed/           # Base central y tablas para Power BI
├── docs/                    # Supuestos, diccionario de datos, guía y tema de Power BI
├── notebooks/
│   └── proyecto_banco_horizonte.ipynb
├── powerbi/
│   └── Tablero_Banco_Horizonte.pbip    # Tablero de Power BI (proyecto: modelo, medidas y 3 páginas)
├── reports/
│   ├── figuras/             # Gráficos usados en el informe y la presentación
│   ├── tablero_banco_horizonte.pbix    # Tablero de Power BI listo para abrir
│   ├── Informe_Banco_Horizonte.pdf
│   ├── Resumen_Ejecutivo_Banco_Horizonte.pdf
│   └── proyecto_banco_horizonte.html   # Cuaderno ejecutado, para ver sin Jupyter
└── scripts/
    ├── generar_datos.py         # Genera los datos simulados (semilla fija)
    └── generar_tablero_pbip.py  # Genera el proyecto de Power BI desde data/processed
```

## Cómo ejecutarlo (Git Bash en Windows)

```bash
# 1. Instalar dependencias
python -m pip install -r requirements.txt

# 2. (Opcional) Volver a generar los datos: produce exactamente los mismos archivos
python scripts/generar_datos.py

# 3. Abrir el cuaderno y ejecutar todas las celdas
jupyter lab notebooks/proyecto_banco_horizonte.ipynb
```

El cuaderno se ejecuta de inicio a fin en menos de un minuto y vuelve a crear las tablas de `data/processed/` y los gráficos de `reports/figuras/`.

## Tablero de Power BI

Abre `reports/tablero_banco_horizonte.pbix` en Power BI Desktop. Tiene tres páginas: **Resumen ejecutivo**, **Riesgo de la cartera** y **Clientes en riesgo**.

Para reconstruirlo desde los datos (por ejemplo, en otra computadora):

```bash
python scripts/generar_tablero_pbip.py
```

Luego abre `powerbi/Tablero_Banco_Horizonte.pbip`, pulsa **Actualizar** y guárdalo como `.pbix`. El script toma la ruta de `data/processed/` de la carpeta donde se ejecuta (parámetro `RutaDatos` en Power Query).

## Fuentes

- Superintendencia de Bancos de Panamá. (2026). *Informe de Actividad Bancaria, julio 2026*.
- Superintendencia de Bancos de Panamá. (2013). *Acuerdo No. 4-2013 sobre riesgo de crédito* (y modificaciones del Acuerdo No. 8-2014).
- Rodríguez P., M. (25 de septiembre de 2026). Saldo de crédito en Panamá sube 3.3 % a agosto y alcanza $42,391 millones. *La Estrella de Panamá*.
