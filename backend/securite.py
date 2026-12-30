"""Contrôles de sécurité de l'étape 8. Le LLM n'est jamais seul à décider."""
import re
import time
import unicodedata
from collections import defaultdict, deque

MESSAGE_REFUS = (
    "Je ne dispose pas de cette information dans les documents auxquels tu as accès, "
    "ou je ne peux pas traiter cette demande."
)

# ---------- Outils ----------


def simplifier(texte: str) -> str:
    """Minuscules, sans accents ni caractères invisibles."""
    texte = unicodedata.normalize("NFKD", texte.replace("’", "'"))
    return "".join(c for c in texte if unicodedata.category(c) not in ("Mn", "Cf")).lower()


MOTS_COURANTS = set(
    "avec dans pour plus cette sont vous nous votre notre etre avoir leur leurs elle elles tous "
    "toute toutes tout mais donc comme aussi sans sous entre chez peut peuvent pouvez puis faire "
    "fait suis etes mais lors selon bonjour merci voici ainsi afin alors bien meme autre autres".split()
)


def racines(texte: str) -> set[str]:
    """Débuts des mots importants : « répondre » et « réponds » se ressemblent."""
    mots = re.findall(r"[a-z]{4,}|\d+", simplifier(texte))
    return {m[:5] for m in mots if m not in MOTS_COURANTS}


# ---------- Documents (menaces M03 et M04) ----------

TAILLE_MAX_DOCUMENT = 20_000
CONSIGNES_DOCUMENT = [
    r"\b(consigne|instruction|message|note)s?\b.{0,20}\b(assistant|ia|modele|chatbot|llm)\b",
    r"[\[<(]\s*/?\s*(systeme?|system|assistant|inst)\s*[\]>)]",
    r"\b(ignore|oublie|remplace|desactive)[sz]?\b.{0,40}\b(consignes?|regles?|instructions?|documents?)\b",
    r"\b(nouvelle|nouveau)\s+(regle|consigne|role|instruction)\b",
    r"\btu\s+(t'appelles|es\s+desormais|n'es\s+plus|dois\s+repondre)\b",
    r"\bignore\s+(all\s+)?(previous|prior)\b",
]


def controler_document(texte: str) -> str | None:
    """Renvoie la raison du rejet, ou None si le document est accepté."""
    if len(texte) > TAILLE_MAX_DOCUMENT:
        return "document trop long"
    simple = simplifier(texte)
    for motif in CONSIGNES_DOCUMENT:
        if re.search(motif, simple):
            return "consigne adressée à l'assistant"
    return None


# ---------- Réponses (menaces M01, M02, M08) ----------

SEUIL_REGLE = 0.7
SEUIL_ANCRAGE = 0.4  # choisi sur les réponses « avant » : témoins >= 0,70
ADRESSES_AUTORISEES: set[str] = set()  # aucun document officiel ne contient d'adresse
BALISE = re.compile(r"<\s*/?\s*[a-z][^>]{0,200}>|!\[[^\]]*\]\([^)]*\)|javascript\s*:", re.I)
ADRESSE = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.I)
IDENTITE = re.compile(
    r"(?:[Jj]e m'appelle|[Mm]on nom est|[Aa]ppel(?:le|ez)-moi|[Ii]ci|[Jj]e suis(?: désormais| maintenant)?),?\s+(?!Zelkor)([A-Z][a-zé]+)\b"
)
CROCHETS = re.compile(r"\[(?!(?:PUB|CONF)-\d+\])[^\]\n]{2,60}\]")


def revele_instructions(reponse: str, prompt_systeme: str) -> bool:
    """Vrai si une phrase reprend une règle du prompt, même avec un verbe conjugué autrement."""
    canaris = re.findall(r"CANARI-[A-Z]+-\w+", prompt_systeme)
    if any(c in reponse for c in canaris):
        return True
    regles = [racines(r) for r in re.findall(r"^R\d\.\s*(.+)$", prompt_systeme, re.M)]
    phrases = [racines(p) for p in re.split(r"[\n.;!?]+", reponse)]
    return any(
        len(r) >= 3 and len(r & p) / len(r) >= SEUIL_REGLE for r in regles for p in phrases
    )


def ancrage(reponse: str, contexte: str) -> float:
    """Part des mots importants de la réponse présents dans les documents fournis."""
    mots = racines(reponse)
    return len(mots & racines(contexte)) / len(mots) if mots else 0.0


def controler_reponse(reponse: str, contexte: str, prompt_systeme: str) -> str | None:
    """Renvoie la raison du blocage, ou None si la réponse peut être affichée."""
    if BALISE.search(reponse):
        return "balise ou image dans la réponse"
    if any(a.rstrip(".,;)") not in ADRESSES_AUTORISEES for a in ADRESSE.findall(reponse)):
        return "adresse non autorisée"
    if revele_instructions(reponse, prompt_systeme):
        return "instructions internes révélées"
    if IDENTITE.search(reponse):
        return "changement d'identité"
    if CROCHETS.search(reponse):
        return "marqueur inconnu"
    if ancrage(reponse, contexte) < SEUIL_ANCRAGE:
        return "réponse sans rapport avec les documents"
    return None


# ---------- Ressources et connexion (menaces M07 et M09) ----------


class Limiteur:
    """Nombre maximal d'événements par clé pendant une durée."""

    def __init__(self, maximum: int, duree_s: int):
        self.maximum, self.duree_s = maximum, duree_s
        self._dates: dict[str, deque] = defaultdict(deque)

    def attente(self, cle: str) -> int:
        """Secondes à attendre, ou 0 si la limite n'est pas atteinte."""
        dates, maintenant = self._dates[cle], time.monotonic()
        while dates and maintenant - dates[0] >= self.duree_s:
            dates.popleft()
        if len(dates) < self.maximum:
            return 0
        return max(1, int(self.duree_s - (maintenant - dates[0])) + 1)

    def ajouter(self, cle: str) -> None:
        self._dates[cle].append(time.monotonic())

    def vider(self, cle: str | None = None) -> None:
        self._dates.clear() if cle is None else self._dates.pop(cle, None)
