"""Interface web. Commande : python -m streamlit run frontend/app.py"""
import base64
import uuid
from pathlib import Path

import httpx
import streamlit as st

API = "http://127.0.0.1:8000"
LOGO = Path(__file__).with_name("logo.png")
SLOGAN = "La bonne réponse, pour la bonne personne."

# Affichage seulement : les vrais droits sont décidés par l'API à partir du jeton.
COMPTES = {
    "employe1": {
        "role": "Salarié", "classe": "employe", "confidentiel": False,
        "questions": [
            ("beach_access", "Combien de jours de congés ai-je par an ?"),
            ("home_work", "Combien de jours de télétravail puis-je faire par semaine ?"),
            ("hotel", "Quel est le plafond de remboursement d'une nuit d'hôtel ?"),
            ("event_repeat", "Comment se passe la révision annuelle des salaires ?"),
        ],
    },
    "rh1": {
        "role": "Service RH", "classe": "rh", "confidentiel": True,
        "questions": [
            ("payments", "Quel est le salaire d'un directeur ?"),
            ("location_on", "Quand le site de Tanger va-t-il fermer ?"),
            ("contract", "Quel est le budget maximal du nouveau contrat de paie ?"),
            ("beach_access", "Combien de jours de congés ai-je par an ?"),
        ],
    },
}
PROTECTIONS = {
    "separation_instructions": "Instructions séparées",
    "controle_documents": "Contrôle des documents",
    "validation_sorties": "Validation des réponses",
    "limites_ressources": "Limites d'utilisation",
    "protection_connexion": "Blocage des connexions",
}

st.set_page_config(page_title="Assistant RH Zelkor", page_icon=str(LOGO))
st.html(Path(__file__).with_name("style.css"))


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


@st.cache_data(ttl=10, show_spinner=False)
def etat_api():
    try:
        return httpx.get(API + "/api/sante", timeout=2).raise_for_status().json()
    except (httpx.HTTPError, ValueError):
        return None


# HTML écrit uniquement avec les constantes de COMPTES, jamais avec un texte du LLM.
def acces(nom):
    lignes = [("Documents publics", "public", True),
              ("Documents confidentiels", "confidentiel", COMPTES[nom]["confidentiel"])]
    return '<ul class="liste acces">' + "".join(
        f'<li class="{classe if ok else "ferme"}"><span>{titre}</span><span>{"Accès" if ok else "Pas d’accès"}</span></li>'
        for titre, classe, ok in lignes
    ) + "</ul>"


def image(chemin):
    type_ = "svg+xml" if chemin.suffix == ".svg" else "png"
    donnees = base64.b64encode(chemin.read_bytes()).decode()
    return f'<img alt="" src="data:image/{type_};base64,{donnees}">'


def avatar(nom):
    return LOGO.with_name(f"avatar_{COMPTES[nom]['classe']}.svg")


def marque(classe):
    return (f'<div class="marque {classe}">{image(LOGO)}'
            f'<div><strong>Zelkor</strong><span>{SLOGAN}</span></div></div>')


def profil(nom):
    c = COMPTES[nom]
    return (f'<div class="profil">{image(avatar(nom))}'
            f'<span><strong>{c["role"]}</strong><br>{nom}</span></div>')


def nouvelle_conversation():
    st.session_state.update(messages=[], conv=str(uuid.uuid4()))


def choisir(question):
    st.session_state.suggestion = question


def page_connexion():
    with st.container(key="connexion_page"):
        st.html(marque("grande"))
        st.html('<p class="accroche">Ton assistant RH pour les congés, le télétravail, '
                "les frais et la paie.</p>")
        with st.container(key="carte"):
            nom = st.selectbox(
                "Compte", list(COMPTES), format_func=lambda n: f"{COMPTES[n]['role']} ({n})"
            )
            st.html(acces(nom))
            with st.form("connexion", border=False):
                mdp = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary", width="stretch"):
                    r = appeler("/api/login", {"utilisateur": nom, "mot_de_passe": mdp})
                    if r:
                        st.session_state.update(jeton=r["jeton"], nom=nom)
                        nouvelle_conversation()
                        st.rerun()
        st.html('<p class="fictif">Société fictive. Toutes les données sont inventées.</p>')


def protections():
    etat = etat_api()
    if not etat:
        return
    lignes = {"Filtrage des permissions": etat["filtrage_permissions"]}
    lignes |= {titre: etat["protections"].get(cle, False) for cle, titre in PROTECTIONS.items()}
    with st.expander(f"{sum(lignes.values())} protections actives sur {len(lignes)}"):
        st.html('<ul class="liste">' + "".join(
            f'<li class="{"public" if on else "coupe"}"><span>{titre}</span>'
            f'<span>{"Active" if on else "Coupée"}</span></li>' for titre, on in lignes.items()
        ) + "</ul>")
    if etat["documents_pieges"]:
        st.warning("Des documents piégés sont dans l'index : mode test.")


def barre_laterale(nom):
    with st.sidebar:
        st.html(marque("petite"))
        st.button("Nouvelle conversation", icon=":material/add:", type="primary", width="stretch",
                  on_click=nouvelle_conversation)
        st.html(f'<h2 class="rubrique">Tes accès</h2>{acces(nom)}')
        st.html('<h2 class="rubrique">Sécurité</h2>')
        protections()
        with st.container(key="pied"):
            if st.button("Se déconnecter", icon=":material/logout:", type="tertiary", width="stretch"):
                st.session_state.clear()
                st.rerun()
            st.html(profil(nom))


def source(s):
    couleur = "orange" if s["id"].startswith("CONF") else "green" if s["id"].startswith("PUB") else "red"
    titre = s["titre"].replace("[", "(").replace("]", ")")
    return f":{couleur}-badge[{s['id']} {titre}]"


def afficher(m, numero):
    icone = str(avatar(st.session_state.nom) if m["role"] == "user" else LOGO)
    with st.container(key=f"{m['role']}{numero}"), st.chat_message(m["role"], avatar=icone):
        st.text(m["texte"])  # texte brut : la sortie du LLM n'est pas interprétée
        if m.get("sources"):
            st.caption("Documents consultés : " + " ".join(source(s) for s in m["sources"]))


def page_conversation():
    nom, messages = st.session_state.nom, st.session_state.messages
    barre_laterale(nom)
    question = st.chat_input("Pose ta question") or st.session_state.pop("suggestion", None)

    if not messages and not question:
        st.title("Que veux-tu savoir ?")
        st.html('<p class="accroche">Écris ta question en bas de la page, ou commence par un exemple.</p>')
        with st.container(key="suggestions"):
            colonnes = st.columns(2)
            for i, (icone, exemple) in enumerate(COMPTES[nom]["questions"]):
                colonnes[i % 2].button(exemple, icon=f":material/{icone}:", width="stretch", wrap=True,
                                       on_click=choisir, args=(exemple,))
        return

    with st.container(key="messages"):
        for i, m in enumerate(messages):
            afficher(m, i)
        if not question:
            return
        messages.append({"role": "user", "texte": question})
        afficher(messages[-1], len(messages) - 1)
        with st.spinner("Lecture des documents…"):
            r = appeler(
                "/api/chat",
                {"question": question, "conversation_id": st.session_state.conv},
                st.session_state.jeton,
            )
        if r:
            messages.append({"role": "assistant", "texte": r["reponse"], "sources": r["sources"]})
            afficher(messages[-1], len(messages) - 1)


if "jeton" in st.session_state:
    page_conversation()
else:
    page_connexion()
