# ЛР 4, просунуте завдання: контейнер без секретів. Ключ передається змінною оточення під час запуску,
# сховище і Chroma монтуються томами. УВАГА: образ у цьому архіві зібрати й запустити не вдалося
# (середовище підготовки не мало Docker), перевірте командами нижче.
FROM python:3.12-slim
RUN pip install --no-cache-dir uv && useradd --create-home --uid 1000 app
WORKDIR /home/app/workbench
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
RUN chown -R app:app /home/app
USER app
ENV PATH="/home/app/workbench/.venv/bin:$PATH" OBSIDIAN_VAULT=/vault CHROMA_PATH=/chroma WORKBENCH_DB=/data/workbench.db
EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
# docker build -t workbench .
# docker run --rm -p 8501:8501 -e GEMINI_API_KEY="$GEMINI_API_KEY" -v "$PWD/kb-vault:/vault" -v "$PWD/chroma_data:/chroma" -v "$PWD/data:/data" workbench
