"""
Descarga el clima diario histórico de 7 ciudades argentinas desde la API de
Open-Meteo (no requiere API key) y lo guarda en data/raw/clima_diario.csv.
Datos: Open-Meteo.com (licencia CC BY 4.0).
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

URL_API = "https://archive-api.open-meteo.com/v1/archive"

# Coordenadas (latitud, longitud) obtenidas en la pre-entrega 4 con OpenWeather
CIUDADES = {
    "Buenos Aires": (-34.6132, -58.3772),
    "Córdoba": (-31.4135, -64.1811),
    "Rosario": (-32.9468, -60.6393),
    "Mendoza": (-32.8908, -68.8272),
    "Salta": (-24.7859, -65.4117),
    "Ushuaia": (-54.8000, -68.3000),
    "Catamarca": (-28.4696, -65.7852),
}
FECHA_INICIO = "2016-01-01"
FECHA_FIN = (date.today() - timedelta(days=1)).isoformat()  # hasta ayer
ARCHIVO_SALIDA = Path("data") / "raw" / "clima_diario.csv"


def descargar():
    """Pide los datos diarios de todas las ciudades en una sola petición."""
    nombres = list(CIUDADES)
    latitudes = [str(CIUDADES[c][0]) for c in nombres]
    longitudes = [str(CIUDADES[c][1]) for c in nombres]
    parametros = {
        "latitude": ",".join(latitudes),
        "longitude": ",".join(longitudes),
        "start_date": FECHA_INICIO,
        "end_date": FECHA_FIN,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "America/Argentina/Buenos_Aires",
    }
    try:
        respuesta = requests.get(URL_API, params=parametros, timeout=60)
    except requests.exceptions.RequestException as error:
        print(f"Error de conexión: {type(error).__name__}. Revisa tu internet y vuelve a intentar.")
        sys.exit(1)

    if respuesta.status_code != 200:
        print(f"Error {respuesta.status_code} de la API: {respuesta.text[:200]}")
        sys.exit(1)

    datos = respuesta.json()
    if isinstance(datos, dict):  # con una sola ciudad la API devuelve un objeto, no una lista
        datos = [datos]
    return nombres, datos


def a_tabla(nombres, datos):
    """Convierte la respuesta JSON en una tabla: una fila por ciudad y día."""
    tablas = []
    for ciudad, bloque in zip(nombres, datos):
        tabla = pd.DataFrame(bloque["daily"])
        tabla.insert(0, "ciudad", ciudad)
        tablas.append(tabla)
    df = pd.concat(tablas, ignore_index=True)
    return df.rename(columns={
        "time": "fecha",
        "temperature_2m_max": "temp_max",
        "temperature_2m_min": "temp_min",
        "precipitation_sum": "precipitacion",
    })


def main():
    print(f"Descargando clima diario de {len(CIUDADES)} ciudades ({FECHA_INICIO} a {FECHA_FIN})...")
    nombres, datos = descargar()
    df = a_tabla(nombres, datos)
    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ARCHIVO_SALIDA, index=False)
    print(f"Listo: {len(df)} filas guardadas en {ARCHIVO_SALIDA}")


if __name__ == "__main__":
    main()