# SkyWatch Leaderboard App

Streamlit app para calcular métricas de los envíos (`submission.csv`) de la competencia y registrar resultados en un leaderboard sustentado por Google Sheets.

## Estructura

```
leaderboard_app/
├── app.py                 # UI + lógica de validación y scoring
├── requirements.txt       # Dependencias para desplegar en Streamlit Cloud u otro hosting
└── data/
    └── ground_truth.csv   # Target real de test (mantener privado)
```

## Uso local

1. Instala dependencias en un entorno limpio:
   ```bash
   pip install -r leaderboard_app/requirements.txt
   ```
2. Ejecuta la app desde la carpeta raíz del repo:
   ```bash
   streamlit run leaderboard_app/app.py
   ```
3. Abre `http://localhost:8501` y prueba con submissions que tengan columnas `id_registro` y `costo_predicho`.

> Si no configuras Google Sheets, los resultados se guardan solo en la sesión de Streamlit para pruebas rápidas.

## Integración con Google Sheets

1. Crea un Google Sheet (p. ej. `SkyWatch_Leaderboard`) con pestaña `leaderboard` y columnas: `timestamp, team_name, document, rmse, mae, n_rows`.
2. En Google Cloud Console:
   - Crea un proyecto y habilita **Google Sheets API**.
   - Crea un **Service Account** y descarga el JSON de credenciales.
3. Comparte el Google Sheet con el correo del service account (permiso Editor).
4. En Streamlit Cloud (o local), agrega a `st.secrets`:

   ```toml
   [gcp_service_account]
   type = "service_account"
   project_id = "..."
   private_key_id = "..."
   private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
   client_email = "service-account@project.iam.gserviceaccount.com"
   client_id = "..."
   token_uri = "https://oauth2.googleapis.com/token"

   leaderboard_sheet_name = "SkyWatch_Leaderboard"
   leaderboard_worksheet = "leaderboard"
   ```

5. Despliega la app en Streamlit Community Cloud u otro hosting conectando el repo y apuntando a `leaderboard_app/app.py`.

## Participantes y reintentos

- El archivo `app.py` incluye la lista de estudiantes con su documento (ver constante `DEFAULT_PARTICIPANTS`). Allí ya quedaron registrados los 13 nombres + Valentina Delahoz.
- Si alguien no está en la lista, la app permite añadirlo temporalmente desde la propia interfaz.
- Las personas pueden subir múltiples intentos; la tabla principal siempre muestra **solo el mejor RMSE por estudiante** y el historial completo queda accesible en un `expander`.

## Delegar / pendientes

- [ ] Generar y resguardar el JSON del service account (mantener fuera del repo público).
- [ ] Crear el Google Sheet, añadir las columnas `timestamp, team_name, document, rmse, mae, n_rows` y compartirlo con el service account.
- [ ] Definir política de resubmissions (mismo equipo varias veces) y, si es necesario, limpiar la hoja de cálculos probados.
- [ ] (Opcional) Añadir autenticación básica o tokens para limitar quién puede subir envíos.

Con esto puedes iniciar la clase, mostrar el leaderboard en vivo y mantener el control del ground truth dentro del repo.
