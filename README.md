# Análisis de datos meteorológicos con DuckDB y SQL

Análisis de casi 11 años de clima diario (01/01/2016 al 07/12/2026) de 7 ciudades
argentinas, usando DuckDB para consultar el archivo CSV directamente con SQL, sin
cargarlo en una base de datos tradicional.

## Datos

- **Fuente:** API histórica de Open-Meteo (reanálisis ERA5), sin API key.
  Weather data by [Open-Meteo.com](https://open-meteo.com/), licencia
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Ciudades:** Buenos Aires, Catamarca, Córdoba, Mendoza, Rosario, Salta y Ushuaia.
- **Variables diarias:** temperatura máxima y mínima (°C) y precipitación (mm).
- **Archivo:** `data/raw/clima_diario.csv`, 27.958 filas (3.994 días por ciudad),
  generado con `descargar_datos.py`.

## Requisitos

- Python 3.11
- Dependencias: `requests`, `pandas`, `duckdb` (ver `requirements.txt`)

## Instalación y ejecución

1. Clonar el repositorio.
2. Crear y activar un entorno virtual:

       py -3.11 -m venv .venv --upgrade-deps
       .\.venv\Scripts\Activate.ps1

3. Instalar dependencias:

       python -m pip install -r requirements.txt

4. Ejecutar el análisis (el CSV ya está incluido en el repositorio):

       python analisis.py

5. Opcional, para descargar datos actualizados hasta el día anterior:

       python descargar_datos.py

## Estructura

| Archivo / carpeta | Contenido |
|---|---|
| `descargar_datos.py` | Descarga los datos de la API y genera el CSV |
| `analisis.py` | Análisis completo con DuckDB |
| `data/raw/clima_diario.csv` | Datos de entrada |
| `resultados/` | Resultado de cada consulta exportado a CSV |

## Qué hace `analisis.py`

1. **Conexión en memoria:** DuckDB corre dentro del script y no crea ningún archivo de base de datos.
2. **Tabla virtual:** el CSV se registra como vista con `read_csv`. Cada consulta lee el archivo
   directamente del disco, sin importarlo a tablas físicas.
3. **Diagnóstico de nulos:** se contaron los valores faltantes de temperatura por ciudad.
   Resultado: **0 nulos** en las 7 ciudades.
4. **Limpieza:** una segunda vista excluye los días sin temperatura máxima o mínima
   (`IS NOT NULL`). Los nulos no se imputan, porque inventar temperaturas distorsionaría
   promedios y récords. Con estos datos el filtro no excluyó ningún día, pero protege el
   análisis si una descarga futura trae valores faltantes.
5. **Cuatro consultas analíticas**, exportadas a `resultados/`:
   - `promedios_mensuales.csv`: promedios de temperatura y lluvia por ciudad y mes.
   - `records_por_ciudad.csv`: récords históricos de calor y frío por ciudad, con su fecha.
   - `dias_calor_extremo.csv`: años con 5 o más días de 35 °C o más
     (`WHERE` + `GROUP BY` + `HAVING`).
   - `resumen_anual.csv`: temperatura media anual, lluvia anual promedio y porcentaje
     de lluvia entre diciembre y marzo, por ciudad.

   Los promedios (mensuales y anuales) usan solo años completos (2016–2025), para que
   el año en curso, incompleto, no los distorsione.

## Tiempos de respuesta

| Consulta | Filas | Tiempo |
|---|---|---|
| Diagnóstico de nulos | 7 | 61,8 ms |
| Promedios mensuales | 84 | 74,6 ms |
| Récords por ciudad | 7 | 69,4 ms |
| Días de calor extremo | 10 | 67,5 ms |
| Resumen anual | 7 | 66,1 ms |

Todas las consultas sobre las 27.958 filas se resolvieron en menos de 80 ms. En la
primera ejecución los promedios mensuales tardaron 188,9 ms: la primera lectura del
archivo desde el disco es más lenta, y en las siguientes el sistema operativo ya lo
tiene en memoria.

## Hallazgos

- **Récords absolutos:** la temperatura más alta del período fue de **42,3 °C en Mendoza**
  (16/12/2023) y la más baja de **−12,6 °C en Ushuaia** (06/08/2024).
- **Ola de calor de enero de 2022:** tres ciudades registraron su récord de calor en la misma
  semana: Rosario 41,0 °C (13/01), Buenos Aires 38,9 °C (14/01) y Catamarca 41,2 °C (16/01).
  Ese año también encabeza los días de calor extremo en Catamarca, Córdoba y Rosario.
- **Catamarca es la ciudad más calurosa:** tiene la temperatura media anual más alta
  (20,1 °C) y aparece en 6 de las 10 filas de días de 35 °C o más, con un máximo de
  35 días en 2022.
- **Contraste de lluvias:** Salta es la ciudad más lluviosa (1.557 mm al año en promedio)
  y Mendoza la más seca (299 mm).
- **Lluvias de verano en el norte y el centro:** en Salta, el 68% de la lluvia anual cae
  entre diciembre y marzo (enero promedia 307,7 mm); en Córdoba, el 60%. Buenos Aires es la
  ciudad que menos depende del verano: solo el 38% de su lluvia cae en esos meses.
- **Buenos Aires:** marzo es el mes más lluvioso (138,1 mm) y junio el más seco (49,2 mm).
- **Inviernos marcados en Mendoza:** su temperatura media pasa de 25,3 °C en enero a 8,0 °C
  en julio.

## Limitaciones

Los datos provienen de un reanálisis (ERA5), que estima el clima promediando una zona
alrededor de cada coordenada. Por eso suaviza los valores extremos: los récords pueden ser
algo menores que los medidos por las estaciones meteorológicas locales.

## Por qué DuckDB

- **Consulta directa de archivos:** lee el CSV con SQL, sin importarlo ni crear tablas físicas.
- **Sin servidor:** se instala con `pip` y corre dentro del script; no requiere instalar ni
  configurar una base de datos.
- **Columnar y vectorizado:** las agregaciones se resuelven en milisegundos.

Con este volumen (unas 28.000 filas), cualquier herramienta resuelve las consultas
rápidamente. La ventaja de DuckDB frente a Pandas se vuelve decisiva con millones de filas
o archivos que no entran en memoria, donde puede filtrar y agregar leyendo el archivo por
bloques.