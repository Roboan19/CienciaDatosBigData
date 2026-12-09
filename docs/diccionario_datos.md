# Diccionario de datos

## Datos de origen (`data/raw`)

### Ventas por sucursal

| Archivo | Formato | Columnas |
|---|---|---|
| `ventas_panama.csv` | UTF-8, separador coma, fecha `aaaa-mm-dd` | `id_operacion`, `id_cliente`, `fecha`, `producto`, `monto` |
| `ventas_david.csv` | UTF-8, separador punto y coma, fecha `dd/mm/aaaa`, monto como texto `$1,234.50` | `Operacion`, `Cliente`, `Fecha`, `Tipo_Producto`, `Monto_USD` |
| `ventas_colon.csv` | latin-1, separador coma, códigos `PP`/`TDC`/`AH` | `NUM_OPERACIÓN`, `CÓDIGO_CLIENTE`, `FECHA_DESEMBOLSO`, `PRODUCTO`, `MONTO` |

En tarjetas de crédito, el monto es el **límite aprobado**. En cuentas de ahorro es el depósito inicial.

### `metas_colocacion.xlsx` (hoja `Metas`)

| Columna | Descripción |
|---|---|
| `Mes` | Primer día del mes |
| `Sucursal` | Panamá, David o Colón |
| `Producto` | Préstamo personal o Tarjeta de crédito |
| `Meta_Colocacion_USD` | Monto que la sucursal debía colocar ese mes |

### `banco_horizonte.db` (SQLite, core bancario)

**`clientes`**: `id_cliente`, `sucursal`, `fecha_alta` (inicio de la relación con el banco), `fecha_nacimiento`, `ingreso_mensual`, `tipo_empleo`.

**`creditos`** (foto al 30-nov-2026)

| Columna | Descripción |
|---|---|
| `id_credito` | Igual a `id_operacion` en los archivos de ventas |
| `id_cliente`, `sucursal`, `producto` | Identificación |
| `fecha_desembolso`, `monto_aprobado`, `tasa_anual`, `plazo_meses` | Condiciones del crédito (las tarjetas no tienen plazo) |
| `relacion_cuota_ingreso` | Cuotas de todas las deudas ÷ ingreso, al aprobar |
| `atrasos_previos_12m` | Atrasos registrados en APC en los 12 meses previos |
| `saldo_actual`, `dias_atraso` | Situación al corte |
| `estado` | Vigente, Cancelado o Castigado |
| `peor_atraso_dias` | Peor atraso que tuvo el crédito en su vida |

**`saldos_mensuales`**: `id_credito`, `mes` (`aaaa-mm`), `saldo`, `dias_atraso`, `interes_devengado`, `comisiones`. Un registro por crédito activo y mes.

## Datos procesados (`data/processed`)

| Archivo | Contenido | Uso |
|---|---|---|
| `base_central.csv` | Ventas de las 3 sucursales, limpias y unidas, con el estado del crédito y el perfil del cliente | Base central del caso |
| `pbi_mora_mensual.csv` | Saldo, mora > 30 y > 90, intereses, comisiones y provisión por mes, sucursal y producto | Power BI |
| `pbi_colocacion_vs_meta.csv` | Colocación real y meta por mes, sucursal y producto | Power BI |
| `pbi_cartera_corte.csv` | Créditos vigentes al corte con categoría SBP, provisión, bandas de perfil y puntaje de riesgo | Power BI |
| `pbi_proyeccion_mora.csv` | Mora y provisión real (nov-2026) y proyectada (dic-2026 a feb-2027) | Power BI |
| `clientes_en_riesgo.csv` | Créditos al día con puntaje de riesgo alto, ordenados de mayor a menor | Cobranza preventiva |

Todos los CSV procesados usan UTF-8 con BOM (`utf-8-sig`) para que Excel y Power BI lean bien las tildes.
