import streamlit as st

import api
import ui

EXAMPLES = ["What alerts are active right now?", "Forecast dengue for Vijayawada", "Which districts have the highest cholera risk?",
            "Are there dengue hotspots?", "Will hospitals in Vijayawada have enough beds for dengue?", "Which news signals are credible?"]


def _ask(q: str, lang: str):
    try:
        r = api.post("/assistant/chat", json={"question": q, "lang": lang})
    except api.ApiError as e:
        r = {"answer": f"Sorry, the assistant could not reach the backend: {e}", "evidence": [], "mode": "error", "intent": "error"}
    st.session_state.chat.append({"role": "user", "content": q})
    st.session_state.chat.append({"role": "assistant", "content": r["answer"], "evidence": r["evidence"], "mode": r["mode"]})


def render(ctx):
    lang = ctx["lang"]
    st.title("AI assistant")
    st.caption("Grounded answers: every statement comes from EPIDASH's own computed facts and cites them as [F1], [F2]... "
               "With an ANTHROPIC_API_KEY set on the backend, Claude writes the answer from those same facts (and can reply in Hindi or Telugu).")
    ui.demo_banner(ctx["meta"])
    if "chat" not in st.session_state:
        st.session_state.chat = []
    cols = st.columns(3)
    for i, ex in enumerate(EXAMPLES):
        if cols[i % 3].button(ex, key=f"ex_{i}", width="stretch"):
            _ask(ex, lang)
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m["role"] == "assistant" and m.get("evidence"):
                with st.expander(f"Evidence ({len(m['evidence'])} facts) - mode: {m['mode']}"):
                    for e in m["evidence"]:
                        st.write(f"**{e['id']}** ({e['type']}): {e['text']}")
    q = st.chat_input("Ask about alerts, forecasts, risk, hotspots, beds or signals...")
    if q:
        _ask(q, lang)
        st.rerun()
    if st.session_state.chat and st.button("Clear conversation", key="chat_clear"):
        st.session_state.chat = []
        st.rerun()
