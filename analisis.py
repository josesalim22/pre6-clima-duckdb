"""
Análisis de clima diario con DuckDB: consulta el CSV directamente con SQL,
limpia los nulos de temperatura, calcula agregados y exporta los resultados.
"""
import sys
import time
from pathlib import Path

import duckdb

ARCHIVO_DATOS = "data/raw/clima_diario.csv"
CARPETA_RESULTADOS = Path("resultados")


def ejecutar(con, titulo, consulta, archivo_salida=None):
    """Ejecuta una consulta, muestra el resultado y su tiempo, y opcionalmente lo exporta a CSV."""
    print(f"\n=== {titulo} ===")
    resultado = con.sql(consulta)

    inicio = time.perf_counter()
    filas = resultado.fetchall()  # aquí DuckDB ejecuta realmente la consulta
    milisegundos = (time.perf_counter() - inicio) * 1000

    resultado.show()
    print(f"{len(filas)} filas en {milisegundos:.1f} ms")

    if archivo_salida:
        resultado.write_csv(str(CARPETA_RESULTADOS / archivo_salida))
        print(f"Exportado a {CARPETA_RESULTADOS / archivo_salida}")


def main():
    if not Path(ARCHIVO_DATOS).exists():
        print(f"Error: no se encontró {ARCHIVO_DATOS}. Ejecuta primero: python descargar_datos.py")
        sys.exit(1)
    CARPETA_RESULTADOS.mkdir(exist_ok=True)

    # Conexión en memoria: no se crea ningún archivo de base de datos
    con = duckdb.connect()

    # 1. Registrar el CSV como tabla virtual (vista). DuckDB lo lee directo del disco en cada consulta.
    #    ARCHIVO_DATOS es una ruta fija del código, no un dato ingresado por un usuario.
    con.execute(f"CREATE OR REPLACE VIEW clima_crudo AS SELECT * FROM read_csv('{ARCHIVO_DATOS}')")

    # 2. Diagnóstico: cuántos días y cuántos nulos de temperatura hay por ciudad
    ejecutar(con, "Diagnóstico de nulos por ciudad", """
        SELECT ciudad,
               COUNT(*)                  AS dias,
               COUNT(*) - COUNT(temp_max) AS nulos_temp_max,
               COUNT(*) - COUNT(temp_min) AS nulos_temp_min,
               MIN(fecha)                AS desde,
               MAX(fecha)                AS hasta
        FROM clima_crudo
        GROUP BY ciudad
        ORDER BY ciudad
    """)

    # 3. Limpieza: vista sin días con temperaturas faltantes, más una temperatura media
    con.execute("""
        CREATE OR REPLACE VIEW clima AS
        SELECT ciudad,
               fecha,
               temp_max,
               temp_min,
               (temp_max + temp_min) / 2 AS temp_media,
               precipitacion
        FROM clima_crudo
        WHERE temp_max IS NOT NULL
          AND temp_min IS NOT NULL
    """)

    # 4. Consulta 1: promedios mensuales por ciudad (solo años completos: 2016 a 2025)
    ejecutar(con, "Consulta 1: promedios mensuales por ciudad (2016-2025)", """
        SELECT ciudad,
               month(fecha)                                              AS mes,
               ROUND(AVG(temp_max), 1)                                   AS temp_max_promedio,
               ROUND(AVG(temp_min), 1)                                   AS temp_min_promedio,
               ROUND(AVG(temp_media), 1)                                 AS temp_media_promedio,
               ROUND(SUM(precipitacion) / COUNT(DISTINCT year(fecha)), 1) AS lluvia_mensual_promedio_mm
        FROM clima
        WHERE fecha >= '2016-01-01' AND fecha < '2026-01-01'
        GROUP BY ciudad, mes
        ORDER BY ciudad, mes
    """, "promedios_mensuales.csv")

    # 5. Consulta 2: récords históricos por ciudad
    ejecutar(con, "Consulta 2: récords históricos por ciudad", """
        SELECT ciudad,
               MAX(temp_max)             AS record_calor,
               arg_max(fecha, temp_max)  AS fecha_record_calor,
               MIN(temp_min)             AS record_frio,
               arg_min(fecha, temp_min)  AS fecha_record_frio
        FROM clima
        GROUP BY ciudad
        ORDER BY record_calor DESC
    """, "records_por_ciudad.csv")

    # 6. Consulta 3: años con muchos días de calor extremo (filtro antes y después de agrupar)
    ejecutar(con, "Consulta 3: años con 5 o más días de 35 °C o más", """
        SELECT ciudad,
               year(fecha) AS anio,
               COUNT(*)    AS dias_35_o_mas
        FROM clima
        WHERE temp_max >= 35
        GROUP BY ciudad, anio
        HAVING COUNT(*) >= 5
        ORDER BY dias_35_o_mas DESC, ciudad, anio
        LIMIT 10
    """, "dias_calor_extremo.csv")

    # 7. Consulta 4: resumen anual por ciudad (solo años completos: 2016 a 2025)
    ejecutar(con, "Consulta 4: resumen anual por ciudad (2016-2025)", """
        SELECT ciudad,
               ROUND(AVG(temp_media), 1)                                  AS temp_media_anual,
               ROUND(SUM(precipitacion) / COUNT(DISTINCT year(fecha)), 0) AS lluvia_anual_promedio_mm,
               ROUND(100 * SUM(precipitacion) FILTER (WHERE month(fecha) IN (12, 1, 2, 3))
                         / SUM(precipitacion), 0)                         AS pct_lluvia_dic_a_mar
        FROM clima
        WHERE fecha >= '2016-01-01' AND fecha < '2026-01-01'
        GROUP BY ciudad
        ORDER BY lluvia_anual_promedio_mm DESC
    """, "resumen_anual.csv")

    con.close()
    print("\nAnálisis terminado.")


if __name__ == "__main__":
    main()