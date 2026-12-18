"""Точка входу: uv run streamlit run streamlit_app.py"""

import streamlit as st
from dotenv import load_dotenv

from workbench.config import load_settings, missing_config
from workbench.ui import TITLE, render

load_dotenv()
st.set_page_config(page_title=TITLE, layout="wide")
settings = load_settings()


@st.cache_resource
def get_service():
    """Один сервіс на процес: клієнт Chroma, модель і з'єднання не створюються на кожен перезапуск скрипта."""
    from workbench.real import build_real_service

    return build_real_service(settings)


problems = missing_config(settings)
if problems:
    st.title(TITLE)
    st.error("Робоче місце не налаштовано:\n\n" + "\n".join(f"- {p}" for p in problems))
    st.info(
        "Заповніть `.env` за зразком `.env.example` або запустіть демонстраційний режим: "
        "`PYTHONPATH=. uv run streamlit run tests/demo_app.py`."
    )
    st.stop()

render(get_service(), settings.max_runs_per_session)
