"""Демонстраційний режим:  PYTHONPATH=. uv run streamlit run tests/demo_app.py

Підмінні моделі й тестове сховище: ключ, мережа й справжня база знань не потрібні.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from workbench.demo import build_demo_service
from workbench.ui import TITLE, render

st.set_page_config(page_title=TITLE + " (demo)", layout="wide")
if (
    "svc" not in st.session_state
):  # окремий сервіс на сесію: тести не впливають одне на одного
    st.session_state["svc"] = build_demo_service()
render(st.session_state["svc"], max_runs=3)
