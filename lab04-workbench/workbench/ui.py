"""Інтерфейс Streamlit. Містить лише відображення: уся логіка — в сервісі (workbench.service)."""

import pandas as pd
import streamlit as st

from .service import ConfirmationRequired, ReviewerRequired, Workbench

TITLE = "Робоче місце DevOps-інженера"


def _init_state() -> None:
    st.session_state.setdefault(
        "chat", []
    )  # історія чату зберігається між перезапусками скрипта
    st.session_state.setdefault("runs_used", 0)
    st.session_state.setdefault("last_run", None)
    st.session_state.setdefault("rated", set())


def render_kb_tab(svc: Workbench) -> None:
    st.subheader("Чат із базою знань")
    for msg in st.session_state["chat"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg.get("linked") or msg["text"])
            if msg.get("invalid"):
                st.warning(
                    "Непідтверджені цитати (їх не було серед знайдених фрагментів): "
                    + ", ".join(msg["invalid"])
                )
            if msg.get("sources"):
                links = []
                for ref in msg["sources"]:
                    url = svc.source_link(ref)
                    links.append(f"[{ref}]({url})" if url else ref)
                st.caption("Джерела: " + " · ".join(links))
    question = st.chat_input("Запитайте про свою базу знань…")
    if question:
        st.session_state["chat"].append({"role": "user", "text": question})
        answer = svc.ask_kb(question)
        st.session_state["chat"].append(
            {
                "role": "assistant",
                "text": answer.text,
                "sources": answer.sources,
                "linked": answer.linked_text,
                "invalid": answer.invalid_citations,
            }
        )
        st.rerun()


def render_team_tab(svc: Workbench, max_runs: int) -> None:
    st.subheader("Команда агентів: workflow GitHub Actions")
    left = max_runs - st.session_state["runs_used"]
    st.caption(f"Запусків у цій сесії: {st.session_state['runs_used']} з {max_runs}")
    request = st.text_area(
        "Опис проєкту",
        key="request",
        placeholder="Напр.: Python-проєкт, pytest і ruff на push та pull request, кеш pip",
    )
    if st.button("Запустити команду", type="primary"):
        if left <= 0:
            st.warning(
                f"Ліміт запусків на сесію ({max_runs}) вичерпано. Оновіть сторінку, щоб почати нову сесію."
            )
        elif not request.strip():
            st.warning("Опишіть проєкт.")
        else:
            with st.status("Команда працює…", expanded=True) as status:

                def on_event(item: dict) -> None:
                    st.write(
                        f"**{item['node']}**"
                        + (f" → маршрут `{item['route']}`" if item["route"] else "")
                    )

                run = svc.run_team(request, on_event=on_event)
                status.update(
                    label=f"Готово: {run.status}",
                    state="complete"
                    if run.status in ("approved", "max_iterations")
                    else "error",
                )
            st.session_state["runs_used"] += 1
            st.session_state["last_run"] = run
            st.session_state["yaml_edit"] = run.yaml_text
    run = st.session_state["last_run"]
    if run is None:
        return
    st.divider()
    cols = st.columns(4)
    cols[0].metric("Статус", run.status)
    cols[1].metric("Виклики LLM", run.llm_calls)
    cols[2].metric("Час, с", f"{run.seconds:.1f}")
    cols[3].metric("Ітерацій доопрацювання", run.iterations)
    if run.kb_refs:
        st.caption("Контекст із бази знань: " + " · ".join(run.kb_refs))
    if not run.yaml_text:
        st.error(f"Результату немає: {run.reason or run.status}")
        return
    if run.security_score is not None:
        st.caption(
            f"Безпека: {run.security_score}/10 · Вартість: {run.cost_score}/10 · ≈{run.minutes} хв на запуск"
        )
    edited = st.text_area("ci.yml (можна редагувати)", key="yaml_edit", height=320)
    check = svc.validate_yaml(edited)  # перевірка YAML перед завантаженням
    if check.valid:
        st.success(
            "Перевірка YAML: структура коректна; є on і jobs; усі дії зафіксовано за версією."
        )
    else:
        st.error(
            "Перевірка YAML не пройдена:\n\n"
            + "\n".join(f"- {e}" for e in check.errors)
        )
    st.code(edited, language="yaml")
    if check.valid and run.can_export:
        art = svc.export_artifact(run, edited)
        c1, c2 = st.columns(2)
        c1.download_button(
            "Завантажити ci.yml", art.data, file_name="ci.yml", mime="text/yaml"
        )
        c2.download_button(
            "Завантажити .github/workflows/ci.yml (ZIP)",
            art.zip_data,
            file_name="workflow.zip",
            mime="application/zip",
        )
    else:
        st.info(
            "Завантаження недоступне, доки YAML не пройде перевірку і результат не схвалить devops_lead."
        )
    st.markdown("**Зберегти в базу знань (Inbox/)**")
    title = st.text_input("Назва нотатки", value="CI workflow", key="note_title")
    reviewer = st.text_input(
        "Ім'я рецензента (хто відповідає за запис)", key="reviewer"
    )
    confirmed = st.checkbox(
        "Я переглянув(-ла) результат і підтверджую збереження", key="confirm_save"
    )
    if st.button("Зберегти в Inbox"):
        try:
            path = svc.save_to_kb(run, title, edited, confirmed, reviewer)
            st.success(f"Збережено: {path}")
        except ConfirmationRequired:
            st.warning("Потрібне підтвердження: позначте прапорець перед збереженням.")
        except ReviewerRequired:
            st.warning(
                "Вкажіть ім'я рецензента: запис у базу знань має відповідальну людину."
            )
        except Exception as exc:  # noqa: BLE001 — показуємо причину користувачу
            st.error(f"Не збережено: {exc}")
    if run.run_id not in st.session_state["rated"]:
        st.markdown("**Чи корисний результат?**")
        r1, r2, _ = st.columns([1, 1, 4])
        if r1.button("👍 Так"):
            svc.rate_run(run.run_id, 1)
            st.session_state["rated"].add(run.run_id)
            st.rerun()
        if r2.button("👎 Ні"):
            svc.rate_run(run.run_id, -1)
            st.session_state["rated"].add(run.run_id)
            st.rerun()
    else:
        st.caption("Оцінку збережено в журналі.")


def render_history_tab(svc: Workbench) -> None:
    st.subheader("Історія і метрики")
    s = svc.stats()
    c = st.columns(4)
    c[0].metric("Запусків команди", s.team_runs)
    c[1].metric("Сер. виклики LLM", f"{s.avg_llm_calls:.1f}")
    c[2].metric("Сер. час, с", f"{s.avg_seconds:.1f}")
    c[3].metric("Корисних, %", f"{s.positive_pct:.0f}")
    rows = svc.history()
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("Журнал порожній.")
    st.download_button(
        "Експорт журналу (CSV)",
        svc.export_history_csv(),
        file_name="workbench_history.csv",
        mime="text/csv",
    )


def render(svc: Workbench, max_runs: int = 5) -> None:
    _init_state()
    st.title(TITLE)
    if svc.demo:
        st.warning(
            "ДЕМОНСТРАЦІЙНИЙ РЕЖИМ: підмінні моделі й тестова база знань. Результати не є відповідями Gemini."
        )
    t1, t2, t3 = st.tabs(["База знань", "Команда агентів", "Історія і метрики"])
    with t1:
        render_kb_tab(svc)
    with t2:
        render_team_tab(svc, max_runs)
    with t3:
        render_history_tab(svc)
