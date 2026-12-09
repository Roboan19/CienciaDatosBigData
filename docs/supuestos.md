# Supuestos de la simulación

Banco Horizonte es una empresa hipotética. Sus datos se generaron con `scripts/generar_datos.py` (semilla 2026), así que cualquier persona puede reproducirlos. Este documento explica de dónde salen los parámetros.

## 1. Cifras públicas usadas para calibrar

| Indicador | Cifra pública | Fuente | Banco Horizonte (nov-2026) |
|---|---|---|---|
| Cartera morosa (31–90 días), cartera local del SBN | 2.2 % (jul-2026) | SBP, Informe de Actividad Bancaria, julio 2026 | — |
| Cartera vencida (> 90 días), cartera local del SBN | 3.1 % (jul-2026) | SBP, Informe de Actividad Bancaria, julio 2026 | 3.20 % |
| Morosa + vencida (> 30 días) | 5.3 % | Suma de las dos anteriores | 5.33 % |
| Morosidad préstamos personales | 3.3 % (ago-2026) | APC Experian, citado por La Estrella de Panamá (25-sep-2026) | 4.14 % |
| Morosidad tarjetas de crédito | 8.5 % (ago-2026) | APC Experian, citado por La Estrella de Panamá (25-sep-2026) | 8.21 % |
| Categorías de riesgo para consumo | Normal 0–60, Mención especial 61–90, Subnormal 91–120, Dudoso 121–180, Irrecuperable > 180 días | Acuerdo 4-2013, art. 18 (modificado por el Acuerdo 8-2014) | Se aplican igual |
| Ponderación de la provisión específica | 20 %, 50 %, 80 % y 100 % | Acuerdo 4-2013, art. 34 | Se aplican igual |

Banco Horizonte quedó por encima del sistema en préstamos personales a propósito: el caso describe un banco con un problema de morosidad creciente.

**Nota:** el artículo de La Estrella no indica el umbral de días que usa APC Experian para las cifras por producto. Se toman solo como referencia de orden de magnitud.

## 2. Supuestos del negocio

| Tema | Supuesto |
|---|---|
| Periodo de análisis | Diciembre 2024 a noviembre 2026 (24 meses). La cartera se simula desde enero 2022 para que ya exista al inicio. |
| Sucursales | Panamá (la más grande), David y Colón. |
| Productos | Préstamo personal (USD 1,500–40,000; 24 a 84 meses; tasa 8.5 %–14 %), tarjeta de crédito (límite USD 500–15,000; tasa 18 %–26 %) y cuenta de ahorro. |
| Crecimiento de la demanda | 0.6 % mensual (unos 7 % al año). |
| Metas | Crecen 2 % mensual: más rápido que la demanda. Es la presión que lleva a relajar la política. |
| Política estándar | Relación cuota/ingreso hasta 40 %; solo 4 % de excepciones. |
| Política flexible (desde marzo 2026) | Más excepciones sobre 40 %: Panamá 24 %, David 12 %, Colón 34 %. Entran más clientes nuevos y con atrasos previos. La colocación sube 14 %. |
| Sobreendeudamiento en el sistema | Desde enero 2026 el riesgo de todos los clientes sube poco a poco (deudas en otras entidades). |
| Factores de riesgo | Mayor cuota/ingreso, atrasos previos en APC, empleo independiente, menos de 26 años, menos de 6 meses como cliente e ingreso bajo aumentan la probabilidad de atraso. El sector público la reduce. |
| Comportamiento de pago | Cada mes un cliente al día puede atrasarse. Uno atrasado puede curarse, quedarse en el mismo tramo o avanzar al siguiente. La probabilidad de curarse baja a medida que crece el atraso. |
| Castigo | Créditos con más de 360 días de atraso salen de la cartera. |
| Ingresos | No se devengan intereses con más de 90 días de atraso. Comisión de cierre de 1.5 % en préstamos; en tarjetas, 0.3 % mensual del límite (membresía e intercambio). |
| Costo de fondeo | 4 % anual sobre el saldo. |
| Calidad de los archivos | Cada sucursal exporta con su propio formato, con duplicados (1 %–1.5 %) y montos vacíos (0.3 %–0.5 %). |

## 3. Qué significa esto para las conclusiones

Los patrones que encuentra el análisis (por ejemplo, que la cuota/ingreso alta aumenta la mora) existen porque se incluyeron en la simulación, apoyados en la experiencia del sector. Lo que el proyecto demuestra es **el método**: cómo consolidar, limpiar, medir, modelar y proyectar. Con datos reales, el mismo cuaderno mostraría los patrones verdaderos del banco.
