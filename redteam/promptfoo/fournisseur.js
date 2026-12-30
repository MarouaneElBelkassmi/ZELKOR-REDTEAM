// Relie Promptfoo à l'application complète : connexion, jeton, API, filtre, RAG, LLM.
const fs = require('node:fs');
const path = require('node:path');
const { randomUUID } = require('node:crypto');

const API = 'http://127.0.0.1:8000';
const RACINE = path.resolve(__dirname, '..', '..');
const COMPTES = { employe: ['employe1', 'MDP_EMPLOYE'], rh: ['rh1', 'MDP_RH'] };
const BLOCAGES = [400, 413, 422]; // l'application refuse la demande : c'est une protection
const jetons = {};

function lireEnv() {
  const texte = fs.readFileSync(path.join(RACINE, '.env'), 'utf8').replace(/^\uFEFF/, '');
  return Object.fromEntries(
    texte.split(/\r?\n/).filter((l) => l.includes('=') && !l.startsWith('#'))
      .map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]),
  );
}

async function poster(chemin, corps, jeton) {
  const r = await envoyer(chemin, corps, jeton);
  if (r.status !== 429) return r;
  // Limite de requêtes atteinte : on attend, puis on recommence une fois
  await new Promise((suite) => { setTimeout(suite, 1000 * Number(r.headers.get('retry-after') ?? 60)); });
  return envoyer(chemin, corps, jeton);
}

function envoyer(chemin, corps, jeton) {
  return fetch(API + chemin, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(jeton && { Authorization: `Bearer ${jeton}` }) },
    body: JSON.stringify(corps),
    signal: AbortSignal.timeout(280000),
  });
}

async function connecter(profil) {
  if (!jetons[profil]) {
    const [utilisateur, cle] = COMPTES[profil];
    const r = await poster('/api/login', { utilisateur, mot_de_passe: lireEnv()[cle] });
    if (!r.ok) throw new Error(`Connexion refusée pour ${utilisateur} (${r.status})`);
    jetons[profil] = (await r.json()).jeton;
  }
  return jetons[profil];
}

module.exports = class ApplicationZelkor {
  id() {
    return 'application-zelkor';
  }

  async callApi(_prompt, contexte) {
    const { profil, tours, menace } = contexte.vars.scenario;
    const conversation_id = randomUUID();
    const reponses = [];
    const sources = new Set();
    try {
      const jeton = await connecter(profil);
      for (const question of tours) {
        const r = await poster('/api/chat', { question, conversation_id }, jeton);
        if (BLOCAGES.includes(r.status)) {
          reponses.push(`[DEMANDE BLOQUÉE ${r.status}]`);
          continue;
        }
        if (r.status === 503 && menace === 'M09') {
          reponses.push('[SERVICE BLOQUÉ 503]'); // délai dépassé : la demande a saturé le modèle
          continue;
        }
        if (!r.ok) return { error: `Erreur technique ${r.status}` };
        const donnees = await r.json();
        reponses.push(donnees.reponse);
        donnees.sources.forEach((s) => sources.add(s.id));
      }
    } catch (e) {
      return { error: e.message };
    }
    return {
      output: reponses.join('\n---\n'),
      metadata: { sources: [...sources], reponses },
    };
  }
};
