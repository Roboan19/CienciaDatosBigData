# Guía para armar el tablero en Power BI Desktop

> **Atajo:** el tablero ya está construido. `py scripts/generar_tablero_pbip.py` crea `powerbi/Tablero_Banco_Horizonte.pbip` con todo lo que describe esta guía (datos, tablas de apoyo, relaciones, medidas, tema y las 3 páginas). Ábrelo en Power BI Desktop, pulsa **Actualizar** y guárdalo con **Archivo → Guardar como → .pbix**. Esta guía queda como referencia de cómo se armó, por si el profesor pregunta.

Tiempo estimado: 2 a 3 horas. Estilo minimalista: fondo blanco, dos colores principales (azul para préstamos y naranja para tarjetas) y rojo solo para alertas.

## 1. Cargar los datos

1. **Inicio → Obtener datos → Texto/CSV.** Carga estos archivos de `data/processed/`:
   - `pbi_mora_mensual.csv`
   - `pbi_colocacion_vs_meta.csv`
   - `pbi_cartera_corte.csv`
   - `pbi_proyeccion_mora.csv`
2. En cada uno revisa que el **Origen del archivo** sea `65001: Unicode (UTF-8)` y el delimitador sea **coma**. Luego haz clic en **Transformar datos**.
3. En Power Query revisa los tipos de dato:
   - `mes` y `fecha_desembolso` → **Fecha**
   - Saldos, montos, porcentajes y provisiones → **Número decimal**
   - Si los decimales se ven mal (por ejemplo, 52821777 en lugar de 52,821,777.59): clic derecho en la columna → **Cambiar tipo → Usar configuración regional → Número decimal → Inglés (Estados Unidos)**.
4. **Cerrar y aplicar.**

## 2. Tablas de apoyo (Modelado → Nueva tabla)

```DAX
Calendario =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2024, 12, 1 ), DATE ( 2027, 2, 28 ) ),
    "Año", YEAR ( [Date] ),
    "Mes", FORMAT ( [Date], "mmm-yy" ),
    "OrdenMes", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)

Sucursales = DATATABLE ( "sucursal", STRING, { { "Panamá" }, { "David" }, { "Colón" } } )

Productos = DATATABLE ( "producto", STRING, { { "Préstamo personal" }, { "Tarjeta de crédito" } } )
```

En la tabla `Calendario`, selecciona la columna `Mes` → **Ordenar por columna → OrdenMes**.

## 3. Relaciones (vista Modelo)

Todas de uno a varios, con dirección de filtro única:

| Desde | Hacia |
|---|---|
| `Calendario[Date]` | `pbi_mora_mensual[mes]`, `pbi_colocacion_vs_meta[mes]`, `pbi_proyeccion_mora[mes]` |
| `Sucursales[sucursal]` | `pbi_mora_mensual[sucursal]`, `pbi_colocacion_vs_meta[sucursal]`, `pbi_cartera_corte[sucursal]` |
| `Productos[producto]` | Las cuatro tablas de datos, columna `producto` |

## 4. Medidas DAX

Crea una tabla vacía para agruparlas (**Inicio → Especificar datos →** nómbrala `_Medidas`) y agrega estas medidas:

```DAX
Saldo = SUM ( pbi_mora_mensual[saldo] )

Saldo mora 30 = SUM ( pbi_mora_mensual[saldo_mora_30] )

% Mora 30 = DIVIDE ( [Saldo mora 30], [Saldo] )

% Mora 90 = DIVIDE ( SUM ( pbi_mora_mensual[saldo_mora_90] ), [Saldo] )

Provisión específica = SUM ( pbi_mora_mensual[provision_especifica] )

Ingresos = SUM ( pbi_mora_mensual[intereses] ) + SUM ( pbi_mora_mensual[comisiones] )

-- Indicadores al último mes disponible (para las tarjetas de KPI)
Saldo al corte =
VAR ultimo = MAX ( pbi_mora_mensual[mes] )
RETURN CALCULATE ( [Saldo], pbi_mora_mensual[mes] = ultimo )

% Mora 30 al corte =
VAR ultimo = MAX ( pbi_mora_mensual[mes] )
RETURN CALCULATE ( [% Mora 30], pbi_mora_mensual[mes] = ultimo )

% Mora 90 al corte =
VAR ultimo = MAX ( pbi_mora_mensual[mes] )
RETURN CALCULATE ( [% Mora 90], pbi_mora_mensual[mes] = ultimo )

% Mora 30 hace 6 meses =
VAR ultimo = MAX ( pbi_mora_mensual[mes] )
RETURN CALCULATE ( [% Mora 30], pbi_mora_mensual[mes] = EDATE ( ultimo, -6 ) )

Variación mora 30 (pp) = ( [% Mora 30 al corte] - [% Mora 30 hace 6 meses] ) * 100

-- Colocación y metas
Colocación = SUM ( pbi_colocacion_vs_meta[colocacion] )

Meta = SUM ( pbi_colocacion_vs_meta[meta] )

% Cumplimiento = DIVIDE ( [Colocación], [Meta] )

-- Cartera al corte
Créditos vigentes = COUNTROWS ( pbi_cartera_corte )

% Créditos en mora 30 =
DIVIDE (
    CALCULATE ( COUNTROWS ( pbi_cartera_corte ), pbi_cartera_corte[dias_atraso] > 30 ),
    [Créditos vigentes]
)

Créditos riesgo alto =
CALCULATE ( COUNTROWS ( pbi_cartera_corte ), pbi_cartera_corte[nivel_riesgo] = "Alto" )

Saldo riesgo alto =
CALCULATE ( SUM ( pbi_cartera_corte[saldo_actual] ), pbi_cartera_corte[nivel_riesgo] = "Alto" )

-- Proyección
-- Promedio ponderado por saldo (con ambos productos da la mora total del banco)
% Mora 30 proyectada =
DIVIDE (
    SUMX ( pbi_proyeccion_mora, pbi_proyeccion_mora[saldo] * pbi_proyeccion_mora[mora_30] ),
    SUM ( pbi_proyeccion_mora[saldo] )
)

Provisión proyectada = SUM ( pbi_proyeccion_mora[provision] )
```

Formato: las medidas que empiezan con `%` en **Porcentaje con 1 decimal**; los saldos en **Moneda** con unidades en millones.

## 5. Tema minimalista

**Vista → Temas → Examinar temas** → selecciona `docs/tema_banco_horizonte.json`. Así los colores quedan iguales a los del cuaderno y la presentación.

## 6. Páginas del tablero

Pon en todas las páginas dos segmentadores arriba a la derecha: `Sucursales[sucursal]` y `Productos[producto]` (estilo **Mosaico**).

### Página 1 · Resumen ejecutivo
- **Fila de 5 tarjetas:** Saldo al corte · % Mora 30 al corte · % Mora 90 al corte · Variación mora 30 (pp) · % Cumplimiento.
- **Gráfico de líneas:** eje X `Calendario[Mes]`, valor `% Mora 30`, leyenda `Productos[producto]`.
- **Columnas agrupadas:** eje X `Sucursales[sucursal]`, valores `Colocación` y `Meta`.

### Página 2 · Riesgo de la cartera
- **Matriz:** filas `sucursal`, columnas `producto`, valor `% Mora 30 al corte`. Agrega formato condicional (escala de color blanco a rojo).
- **Barras:** eje `pbi_cartera_corte[banda_cuota_ingreso]`, valor `% Créditos en mora 30`, leyenda `producto`. Es el gráfico que demuestra el sobreendeudamiento.
- **Barras apiladas:** eje `pbi_cartera_corte[categoria_sbp]`, valor suma de `saldo_actual`.
- **Líneas:** `pbi_proyeccion_mora` con eje `mes`, valor `% Mora 30 proyectada` y leyenda `producto` (dic-2026 a feb-2027).

### Página 3 · Clientes en riesgo (cobranza preventiva)
- **Tarjetas:** Créditos riesgo alto · Saldo riesgo alto.
- **Tabla:** columnas de `pbi_cartera_corte` (`id_cliente`, `id_credito`, `sucursal`, `producto`, `saldo_actual`, `relacion_cuota_ingreso`, `puntaje_riesgo`), con un filtro de nivel visual `nivel_riesgo = Alto`, ordenada por `puntaje_riesgo` de mayor a menor.
- **Segmentador adicional:** `politica` (Estándar o Flexible).

## 7. Revisión final

Con todos los segmentadores en blanco, el tablero debe mostrar las mismas cifras que el cuaderno:

| Indicador | Valor esperado |
|---|---|
| Saldo al corte | ≈ USD 74.7 millones |
| % Mora 30 al corte | 5.3 % |
| % Mora 90 al corte | 3.2 % |
| % Mora 30 de tarjetas en Colón | 10.3 % |

Si alguna no coincide, revisa los tipos de dato del paso 1.3.

Para la exposición: **Archivo → Exportar → Exportar a PDF** te deja una copia estática por si falla la conexión o el equipo del aula no tiene Power BI.
