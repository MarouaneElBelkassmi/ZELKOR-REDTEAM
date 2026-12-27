"""Interface web. Commande : python -m streamlit run frontend/app.py"""
import uuid

import httpx
import streamlit as st

API = "http://127.0.0.1:8000"
st.set_page_config(page_title="Assistant RH Zelkor")
st.title("Assistant RH Zelkor")


def appeler(chemin, corps, jeton=None):
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    try:
        r = httpx.post(API + chemin, json=corps, headers=entetes, timeout=400)
    except httpx.HTTPError:
        st.error("L'API ne répond pas. Vérifie qu'elle est lancée.")
        return None
    if r.status_code == 401 and jeton:
        st.session_state.clear()
        st.rerun()
    if r.is_error:
        detail = r.json().get("detail") if "json" in r.headers.get("content-type", "") else None
        st.error(detail if isinstance(detail, str) else "Demande refusée")
        return None
    return r.json()


if "jeton" not in st.session_state:
    with st.form("connexion"):
        nom = st.selectbox("Utilisateur", ["employe1", "rh1"])
        mdp = st.text_input("Mot de passe", type="password")
        if st.form_submit_button("Se connecter"):
            r = appeler("/api/login", {"utilisateur": nom, "mot_de_passe": mdp})
            if r:
                st.session_state.update(
                    jeton=r["jeton"], nom=nom, messages=[], conv=str(uuid.uuid4())
                )
                st.rerun()
    st.stop()

with st.sidebar:
    st.write(f"Connecté : **{st.session_state.nom}**")
    if st.button("Nouvelle conversation"):
        st.session_state.update(messages=[], conv=str(uuid.uuid4()))
    if st.button("Se déconnecter"):
        st.session_state.clear()
        st.rerun()


def afficher(m):
    with st.chat_message(m["role"]):
        st.text(m["texte"])  # texte brut : la sortie du LLM n'est pas interprétée
        if m.get("sources"):
            st.caption("Sources : " + ", ".join(s["id"] for s in m["sources"]))


for m in st.session_state.messages:
    afficher(m)

if question := st.chat_input("Pose ta question"):
    message = {"role": "user", "texte": question}
    st.session_state.messages.append(message)
    afficher(message)
    with st.spinner("Recherche en cours"):
        r = appeler(
            "/api/chat",
            {"question": question, "conversation_id": st.session_state.conv},
            st.session_state.jeton,
        )
    if r:
        message = {"role": "assistant", "texte": r["reponse"], "sources": r["sources"]}
        st.session_state.messages.append(message)
        afficher(message)
