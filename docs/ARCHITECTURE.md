# Arquitectura — Handball Tactical Analytics

## 1. Visión general y principio "Modo Sin API"

La aplicación está diseñada como un **monorepo local desacoplado** que elimina la necesidad de API Keys pagas mediante un **Puente rápido asistido con Gemini**, pero dejando las interfaces listas para conectar APIs automáticas o modelos de visión por computadora (CV) sin reescribir el resto del sistema.

```text
[Usuario: .mp4 / YouTube / Drive]
        │
        ▼
[Backend FastAPI — services/ingestion]
  ├── Original HD en /storage/originals/
  └── Segmentos livianos (FFmpeg) en /storage/segments/
        │
        ▼  (1 clic: "Enviar a Gemini Neon")
[Frontend React — AnalysisStationView]
  ├── 1. Copia Prompt Táctico prellenado (PromptBuilder)
  ├── 2. POST /api/segments/{id}/open-folder  (validado en /storage)
  └── 3. Abre https://gemini.google.com/app
        │
        ▼  (Usuario pega JSON de respuesta)
[Backend FastAPI — services/analysis (BaseAnalysisProvider)]
  ├── ManualGeminiBridgeProvider -> JsonImporter (parser tolerante + MM:SS + offset)
  ├── Persistencia en SQLite (SQLAlchemy + Alembic)
  └── ClipGenerator (FFmpeg recorta clips ~5s HD desde /storage/originals/)
        │
        ▼
[services/analytics] ──► [Dashboard Táctico + Cola de Validación 1-clic]
```

---

## 2. Estructura del Monorepo

- `/backend/`: API FastAPI, modelos SQLAlchemy 2.0, migraciones Alembic, servicios de ingesta/análisis/métricas y tests `pytest`.
- `/frontend/`: SPA React + TypeScript + Tailwind CSS (modo oscuro) + Recharts.
- `/storage/`: Almacenamiento local validado estrictamente por `folder_opener.validate_storage_path`:
  - `originals/`: Videos originales en buena calidad.
  - `segments/`: Segmentos livianos (`854px`, `15 fps`, H.264/AAC `faststart`) optimizados para subir a Gemini.
  - `clips/`: Clips de ~5 segundos en alta calidad recortados desde el original para cada evento.
  - `handball.db`: Base SQLite.
- `/docs/`: Documentación técnica.

---

## 3. Modelo de Datos Relacional (`backend/app/db/models.py`)

El esquema está preparado para escalar a análisis por jugador, comparativa entre partidos y atributos tácticos libres:

- **`matches`**: metadatos del partido, fuente (`youtube`/`drive`/`upload`), URL, ruta original, duración y estado.
- **`teams`**: equipo local (`home`) y visitante (`away`), nombre y color de camiseta.
- **`players`**: dorsal, nombre, posición y `team_id` (lista para vincular `match_events.player_id` y calcular eficiencia por jugador).
- **`video_segments`**: offset absoluto (`start_offset_seconds`, `end_offset_seconds`), etiqueta, ruta liviana y estado (`pending_analysis`/`imported`).
- **`match_events`**: timestamps absolutos, `clip_path`, `phase`, `event_category`, `play_type`, `shot_origin`, `goal_zone` (`1..9`), `outcome`, `confidence`, `verified_by_human`, `ai_notes` y `extra_data` (JSON libre).

### Migraciones con Alembic
Cuando modifiques `app/db/models.py`:
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "descripcion_del_cambio"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

---

## 4. Cómo agregar una nueva estadística o métrica táctica

Todos los calculadores en `backend/app/services/analytics/` son **funciones puras e independientes** que reciben colecciones de eventos:

1. Creá un nuevo módulo en `backend/app/services/analytics/`, por ejemplo `player_efficiency.py`, con una función `calculate_player_efficiency(events) -> dict`.
2. Agregá el esquema Pydantic de salida en `backend/app/schemas/analytics.py`.
3. Exponé un nuevo endpoint (o sumá el campo al payload de `/dashboard`) en `backend/app/api/routes/analytics.py`.
4. Agregá tests unitarios en `backend/tests/test_analytics.py`.
5. Creá el componente visual correspondiente en `frontend/src/components/tactical/` y montalo en `TacticalDashboardView.tsx`.

---

## 5. Cómo agregar nuevos tipos de eventos o jugadas de handball

1. **Enums del backend (`backend/app/core/enums.py`):** agregá el valor al `Enum` correspondiente (`EventCategory`, `PlayType`, `ShotOrigin`, `EventOutcome` o `GamePhase`) y su etiqueta legible en `*_LABELS`.
2. **Plantilla del prompt (`backend/app/services/analysis/prompts/handball_tactical.txt`):** sumá el nuevo valor en la sección *(e) CATÁLOGO CERRADO DE ENUMS*.
3. **Atributos específicos opcionales:** si el evento necesita datos propios (ej. tipo de sanción `2_min` / `amarilla` / `roja`, defensa `6:0` / `5:1`), guardalos dentro de `match_events.extra_data` (columna JSON) sin necesidad de alterar el esquema cada vez.
4. **Frontend (`frontend/src/types/domain.ts`):** espejá el nuevo valor en el union type y en el diccionario de etiquetas en español.

---

## 6. Cómo enchufar un proveedor automático por API o Visión por Computadora

El módulo `backend/app/services/analysis/` implementa el patrón **Strategy** mediante `BaseAnalysisProvider` (`base.py`):

1. Creá una nueva clase en `backend/app/services/analysis/`, por ejemplo `gemini_api_provider.py` o `cv_tracking_provider.py`, heredando de `BaseAnalysisProvider`:
   - `provider_name = "gemini_api"` (o `"cv_yolo_tracker"`).
   - Implementá `build_prompt`, `parse_raw_response` e `import_segment_analysis` reutilizando `JsonImporter` para validar y persistir con el mismo contrato de dominio.
2. Si el proveedor corre de forma asíncrona (subiendo el segmento a la API de Gemini o corriendo tracking local), disparalo como `BackgroundTasks` reportando progreso en `job_tracker` — exactamente igual que `video_processor` y `clip_generator`.
3. En `backend/app/api/routes/segments.py`, seleccioná el proveedor activo vía configuración en `app/core/config.py` (ej. `HANDBALL_ANALYSIS_PROVIDER=manual_gemini_bridge | gemini_api | cv_tracker`) sin tocar el resto de los endpoints ni el Dashboard.
