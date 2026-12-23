# Handball Tactical Analytics — Puente Local con Gemini

Aplicación web local, modular y **100% sin API Key** para el análisis táctico de partidos de handball a partir de archivos `.mp4` locales, links de YouTube o links de Google Drive.

## Flujo principal (Puente rápido con Gemini)
1. Subí un `.mp4` local o pegá un link de YouTube / Google Drive e indicá equipos y colores de camiseta.
2. El backend descarga el original en alta calidad y genera segmentos livianos (`2 tiempos`, `15 min` o `30 min`).
3. En la **Estación de Análisis**, el botón **"Enviar a Gemini Neon"** copia el prompt táctico, abre el Explorador de Windows con el segmento `.mp4` seleccionado y abre `https://gemini.google.com/app` en una nueva pestaña.
4. Arrastrás el archivo a Gemini, pegás el prompt (`Ctrl + V`) y devolvés el JSON a la app.
5. El backend valida el JSON, aplica el offset del segmento, recorta clips de ~5s en alta calidad con `FFmpeg` y alimenta el **Dashboard Táctico** y la **Cola de Validación Rápida**.

## Arranque rápido en Windows
- Doble clic en `start.bat` (recomendado en Windows sin modificar ExecutionPolicy)
- O en PowerShell:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\start.ps1
  ```

La app levanta:
- **Backend FastAPI:** `http://127.0.0.1:8000` (docs Swagger en `/docs`)
- **Frontend React:** `http://localhost:5173`

## Base de datos y reportes compartibles (`base_datos_muniz/`)
Los análisis verificados se exportan a [`base_datos_muniz/`](base_datos_muniz/) para poder verlos y compartirlos sin instalar nada ni subir videos:
- **Dashboards offline (PC o celular + exportar PDF):**
  - `base_datos_muniz/reportes_html/Dashboard_Muñiz_vs_Grilli.html`
  - `base_datos_muniz/reportes_html/Dashboard_Final_copa_andina.html`
- **Excel multi-hoja (7 pestañas):** `base_datos_muniz/Base_Datos_Muniz.xlsx`
- **CSV / JSON portables:** `base_datos_muniz/csv/` y `base_datos_muniz/base_datos_muniz.json`
- **Actualizar tras un nuevo partido:** ejecutar `Exportar_Base_Datos.bat` (o `python exportar_base_datos.py`).

## Arquitectura y extensión
Consultá [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) para ver el diseño modular, el esquema relacional y cómo agregar nuevas métricas, eventos de handball o un proveedor automático por API/CV en el futuro.
