"""Streamlit app para el leaderboard SkyWatch."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st

try:  # Dependencias opcionales para Google Sheets
    import gspread
    from google.oauth2.service_account import Credentials
except Exception:  # pragma: no cover - Streamlit Cloud instalara dependencias reales
    gspread = None
    Credentials = None

st.set_page_config(page_title="SkyWatch Leaderboard", page_icon="🛰️", layout="wide")

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
GROUND_TRUTH_PATH = DATA_DIR / "ground_truth.csv"
EXPECTED_COLUMNS = {"id_registro", "costo_predicho"}
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
DEFAULT_PARTICIPANTS = [
    {"name": "Gloria Camila Borda Lemus", "document": "1020832706"},
    {"name": "Brian Steven Hernandez Romero", "document": "1022410500"},
    {"name": "Dayan Pineda Ramírez", "document": "1033735259"},
    {"name": "Edwin Danilo Montealegre Pinzón", "document": "1022363563"},
    {"name": "Santiago Murcia Alzate", "document": "1032492383"},
    {"name": "José Oswaldo Cubillos Martínez", "document": "1007365476"},
    {"name": "Juan Miguel Rodríguez Trujillo", "document": "1003895994"},
    {"name": "Luis Fernando García Arenas", "document": "79350733"},
    {"name": "Mahira Carolina Robles Polo", "document": "1018437788"},
    {"name": "Paola Andrea García Arenas", "document": "1010192456"},
    {"name": "Jose Hector Sanchez Lopez", "document": "80777543"},
    {"name": "Diana Daniela Porras Toledo", "document": "1016026886"},
    {"name": "Valentina Delahoz", "document": ""},
]
ADD_PARTICIPANT_OPTION = "➕ Agregar participante que no está en la lista"
SELECT_PLACEHOLDER = "Selecciona tu nombre"

# ---------------------------------------------------------------------------
# Utilidades de datos
# ---------------------------------------------------------------------------


def load_ground_truth() -> pd.DataFrame:
    df = pd.read_csv(GROUND_TRUTH_PATH)
    return df[["id_registro", "costo_operacion_mensual"]]


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


@st.cache_data(show_spinner=False)
def get_ground_truth_stats() -> dict:
    df = load_ground_truth()
    return {
        "rows": len(df),
        "min_id": int(df["id_registro"].min()),
        "max_id": int(df["id_registro"].max()),
    }


# ---------------------------------------------------------------------------
# Google Sheets helpers
# ---------------------------------------------------------------------------


def get_worksheet() -> Optional["gspread.Worksheet"]:
    if gspread is None or Credentials is None:
        return None
    if "gcp_service_account" not in st.secrets:
        return None

    creds_info = st.secrets["gcp_service_account"]
    sheet_name = st.secrets.get("leaderboard_sheet_name", "SkyWatch_Leaderboard")
    worksheet_name = st.secrets.get("leaderboard_worksheet", "leaderboard")

    credentials = Credentials.from_service_account_info(creds_info, scopes=SCOPES)
    client = gspread.authorize(credentials)
    try:
        return client.open(sheet_name).worksheet(worksheet_name)
    except gspread.SpreadsheetNotFound:
        st.error(f"No encuentro la hoja '{sheet_name}'. Comparte el Google Sheet con el service account.")
    except gspread.WorksheetNotFound:
        st.error(f"La pestaña '{worksheet_name}' no existe. Crea la hoja antes de registrar envios.")
    except Exception as exc:  # pragma: no cover
        st.error(f"Error conectando a Google Sheets: {exc}")
    return None


worksheet = get_worksheet()


def log_submission(team: str, document: str, rmse_value: float, mae_value: float, rows: int) -> None:
    timestamp = dt.datetime.utcnow().isoformat()
    payload = {
        "timestamp": timestamp,
        "team_name": team,
        "document": document,
        "rmse": rmse_value,
        "mae": mae_value,
        "n_rows": rows,
    }
    if worksheet is not None:
        worksheet.append_row(
            [
                payload["timestamp"],
                payload["team_name"],
                payload["document"],
                payload["rmse"],
                payload["mae"],
                payload["n_rows"],
            ]
        )
    else:
        # Fallback local (solo persiste durante la sesion)
        st.session_state.setdefault("local_submissions", []).append(payload)


def fetch_leaderboard() -> pd.DataFrame:
    if worksheet is not None:
        try:
            data = worksheet.get_all_records()
            if not data:
                return pd.DataFrame(columns=["timestamp", "team_name", "document", "rmse", "mae", "n_rows"])
            return pd.DataFrame(data)
        except Exception as exc:  # pragma: no cover
            st.warning(f"No pude leer el leaderboard remoto: {exc}")
    local = st.session_state.get("local_submissions", [])
    return pd.DataFrame(local)


def participant_identifier(name: str, document: str) -> str:
    doc = (document or "").strip()
    if doc:
        return doc
    return name.strip().lower()


def prepare_best_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["rmse"] = pd.to_numeric(df["rmse"], errors="coerce")
    df["mae"] = pd.to_numeric(df["mae"], errors="coerce")
    df["participant_id"] = df.apply(lambda row: participant_identifier(row["team_name"], row.get("document", "")), axis=1)
    df = df.sort_values(["participant_id", "rmse", "timestamp"])
    best = df.groupby("participant_id", as_index=False).first()
    attempt_counts = df.groupby("participant_id")["rmse"].count().reset_index(name="attempts")
    best = best.merge(attempt_counts, on="participant_id")
    best = best.rename(
        columns={
            "team_name": "Estudiante",
            "document": "Documento",
            "rmse": "RMSE",
            "mae": "MAE",
            "timestamp": "Timestamp",
            "attempts": "Intentos",
            "n_rows": "Filas",
        }
    )
    return best[["Estudiante", "Documento", "RMSE", "MAE", "Intentos", "Filas", "Timestamp"]]


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

st.title("SkyWatch Drones · Leaderboard individual")
st.caption("Selecciona tu nombre, sube tu submission.csv y la app guardará tu mejor RMSE automáticamente.")

stats = get_ground_truth_stats()
with st.expander("Detalles del dataset de evaluacion"):
    st.write(
        f"Ground truth privado con **{stats['rows']}** filas (IDs {stats['min_id']}–{stats['max_id']})."
        " Las columnas esperadas del submission son `id_registro` y `costo_predicho`."
    )

if "extra_participants" not in st.session_state:
    st.session_state["extra_participants"] = []


def get_participant_options() -> tuple[list[str], dict[str, dict[str, str]]]:
    combined = DEFAULT_PARTICIPANTS + st.session_state["extra_participants"]
    mapping: dict[str, dict[str, str]] = {}
    option_list = [SELECT_PLACEHOLDER]
    for person in combined:
        label = f"{person['name']} — {person['document'] or 'Sin documento'}"
        mapping[label] = person
        option_list.append(label)
    option_list.append(ADD_PARTICIPANT_OPTION)
    return option_list, mapping


options, participants_map = get_participant_options()
selection = st.selectbox("Selecciona tu nombre (intento individual)", options=options, key="participant_select")

selected_participant: Optional[dict] = None
if selection == SELECT_PLACEHOLDER:
    st.info("Selecciona tu nombre o agrega uno nuevo si no apareces en la lista.")
elif selection == ADD_PARTICIPANT_OPTION:
    st.write("Agrega un participante temporal (solo visible durante esta sesión).")
    new_name = st.text_input("Nombre completo", key="new_participant_name")
    new_doc = st.text_input("Documento / ID", key="new_participant_doc")
    if st.button("Guardar nuevo participante"):
        if not new_name.strip():
            st.error("El nombre es obligatorio.")
        else:
            st.session_state["extra_participants"].append({"name": new_name.strip(), "document": new_doc.strip()})
            st.success(f"{new_name} agregado a la lista.")
            # Streamlit >=1.29 recomienda usar st.rerun() en lugar de experimental_rerun
            st.rerun()
else:
    selected_participant = participants_map[selection]

uploaded_file = st.file_uploader("Sube tu archivo submission.csv", type=["csv"])

st.divider()

ground_truth = load_ground_truth()


def validate_submission(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    if not EXPECTED_COLUMNS.issubset(df.columns):
        missing = EXPECTED_COLUMNS - set(df.columns)
        st.error(f"Faltan columnas obligatorias: {', '.join(missing)}")
        return None

    if df["id_registro"].duplicated().any():
        st.error("`id_registro` no debe repetirse en el CSV.")
        return None

    if len(df) != len(ground_truth):
        st.warning(
            f"Tu archivo tiene {len(df)} filas pero se esperan {len(ground_truth)}. "
            "Aun asi intentare cruzarlo, revisa si te falta algun ID."
        )

    return df[["id_registro", "costo_predicho"]]


def score_submission(sub_df: pd.DataFrame) -> Optional[dict]:
    merged = ground_truth.merge(sub_df, on="id_registro", how="left")
    if merged["costo_predicho"].isna().any():
        missing = merged[merged["costo_predicho"].isna()]["id_registro"].tolist()[:5]
        st.error(f"Faltan predicciones para algunos IDs (primeros): {missing}")
        return None

    y_true = merged["costo_operacion_mensual"].to_numpy()
    y_pred = merged["costo_predicho"].to_numpy()
    return {"rmse": rmse(y_true, y_pred), "mae": mae(y_true, y_pred), "rows": len(merged)}


if uploaded_file and selected_participant:
    try:
        submission_df = pd.read_csv(uploaded_file)
    except Exception as exc:  # pragma: no cover
        st.error(f"No pude leer el CSV: {exc}")
        submission_df = None

    if submission_df is not None:
        cleaned = validate_submission(submission_df)
        if cleaned is not None:
            scores = score_submission(cleaned)
            if scores is not None:
                st.success(f"{selected_participant['name']} · RMSE: {scores['rmse']:.2f} · MAE: {scores['mae']:.2f}")
                log_submission(
                    selected_participant["name"],
                    selected_participant.get("document", ""),
                    scores["rmse"],
                    scores["mae"],
                    scores["rows"],
                )
else:
    st.info("Selecciona tu nombre y sube tu CSV para evaluar.")

# Leaderboard
st.subheader("🏆 Leaderboard (mejor intento por estudiante)")
lb_df = fetch_leaderboard()
if lb_df.empty:
    st.write("Aún no hay envíos registrados.")
else:
    best_table = prepare_best_table(lb_df)
    st.dataframe(best_table.reset_index(drop=True), use_container_width=True)
    with st.expander("Ver historial completo de intentos"):
        history = lb_df.rename(
            columns={
                "team_name": "Estudiante",
                "document": "Documento",
                "rmse": "RMSE",
                "mae": "MAE",
                "timestamp": "Timestamp",
                "n_rows": "Filas",
            }
        )
        st.dataframe(history.sort_values("Timestamp", ascending=False), use_container_width=True)

st.caption(
    "Recuerda: este leaderboard usa Google Sheets cuando hay credenciales configuradas. "
    "Sin credenciales, los envíos solo viven en tu sesión local para pruebas."
)
