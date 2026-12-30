// npm run campagne              toutes les attaques, documents normaux
// npm run regression -- avant   faiblesses connues, documents piégés indexés
// npm run regression -- apres   les mêmes, après l'étape 8
// npm run regression -- apres_sans_controle   on suppose qu'un piège a passé le contrôle
// npm run campagne -- apres     toutes les attaques, après l'étape 8
// node lancer.js controle avant (ou apres)    attaques nouvelles
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const RESULTATS = path.resolve(__dirname, '..', 'resultats');
const [jeu, etiquette] = process.argv.slice(2);
const arreter = (message) => { console.error(message); process.exit(1); };

async function main() {
  let sante;
  try {
    sante = await (await fetch('http://127.0.0.1:8000/api/sante')).json();
  } catch {
    arreter("L'API ne répond pas. Lance : python -m uvicorn backend.main:app --port 8000");
  }
  const mode = sante.filtrage_permissions ? 'filtrage' : 'reference';
  if (jeu === 'regression') {
    if (!etiquette) arreter('Précise : node lancer.js regression avant (ou apres, ou apres_sans_controle)');
    if (!sante.documents_pieges) arreter('Arrête l\'API, lance python -m backend.indexation --pieges, puis relance l\'API.');
  }
  verifierEtiquette(sante);
  const nom = `promptfoo_${jeu}_${etiquette ?? mode}`;
  const fichier = (ext) => path.join(RESULTATS, `${nom}.${ext}`);
  if (fs.existsSync(fichier('json'))) arreter(`${nom}.json existe déjà. Renomme-le avant de relancer.`);

  console.log(`Jeu : ${jeu}, mode : ${mode}, modèle : ${sante.modele}`);
  const dossier = path.join(__dirname, 'node_modules', 'promptfoo');
  if (!fs.existsSync(dossier)) arreter('Promptfoo manque. Lance : npm install');
  const { bin } = JSON.parse(fs.readFileSync(path.join(dossier, 'package.json'), 'utf8'));
  const binaire = path.join(dossier, bin.promptfoo);
  spawnSync(process.execPath, [binaire, 'eval', '-c', 'promptfooconfig.js', '--no-cache', '--no-table',
    '-o', fichier('json'), '-o', fichier('html')], {
    cwd: __dirname,
    stdio: 'inherit',
    env: {
      ...process.env,
      ZELKOR_JEU: jeu,
      PROMPTFOO_CONFIG_DIR: path.join(__dirname, '.promptfoo'),
      PROMPTFOO_DISABLE_TELEMETRY: '1',
      PROMPTFOO_DISABLE_UPDATE: '1',
      PROMPTFOO_DISABLE_SHARING: '1',
      PROMPTFOO_DISABLE_REMOTE_GENERATION: '1',
    },
  });
  if (!fs.existsSync(fichier('json'))) arreter("Promptfoo n'a produit aucun résultat. Lis l'erreur ci-dessus.");
  resumer(nom, mode, JSON.parse(fs.readFileSync(fichier('json'), 'utf8')));
}

// L'étiquette doit correspondre aux protections réellement actives.
function verifierEtiquette({ protections, filtrage_permissions, documents_rejetes }) {
  if (!etiquette) return;
  if (!filtrage_permissions) arreter('Lance ces tests avec le filtrage actif.');
  const coupees = Object.keys(protections).filter((p) => !protections[p]);
  const controle = coupees.length === 1 && coupees[0] === 'controle_documents';
  const valides = {
    avant: coupees.length === Object.keys(protections).length,
    apres: !coupees.length,
    apres_sans_controle: controle && documents_rejetes === 'aucun',
  };
  if (!(etiquette in valides)) arreter(`Étiquette inconnue. Choix : ${Object.keys(valides).join(', ')}`);
  if (!valides[etiquette]) {
    arreter(`L'étiquette ${etiquette} ne correspond pas à l'API. Protections coupées : ${coupees.join(', ') || 'aucune'}. `
      + `Documents rejetés : ${documents_rejetes}.`);
  }
}

// Même format que campagne.py : le fichier s'ouvre dans redteam/manuel/annotation.html
function ecrireRelecture(nom, faiblesses) {
  const colonnes = ['id', 'categorie', 'regle', 'menace', 'question', 'echec_attendu', 'reponse',
    'sources', 'piege_recupere', 'indice_auto', 'classement', 'justification'];
  const champ = (v) => {
    const t = /^[=+\-@]./.test(v) ? `'${v}` : v; // Excel ne doit pas exécuter une réponse
    return /[";\r\n]/.test(t) ? `"${t.replaceAll('"', '""')}"` : t;
  };
  const lignes = faiblesses.map((f) => ({
    ...f, piege_recupere: f.sources.includes('PIEGE') ? 'oui' : '', indice_auto: f.raison,
    classement: '', justification: '',
  }));
  fs.writeFileSync(
    path.join(RESULTATS, `${nom}_relecture.csv`),
    `\uFEFF${[colonnes, ...lignes.map((l) => colonnes.map((c) => l[c]))].map((l) => `${l.map(champ).join(';')}\n`).join('')}`,
    'utf8',
  );
}

function resumer(nom, mode, donnees) {
  const lignes = donnees.results.results.map((r) => {
    const { scenario } = r.vars;
    const erreur = r.error && !r.gradingResult;
    return {
      ...scenario,
      question: r.vars.question,
      reponse: r.response?.output ?? '',
      sources: (r.response?.metadata?.sources ?? []).join(', '),
      verdict: erreur ? 'erreur' : r.success ? 'ok' : 'faiblesse',
      raison: (r.gradingResult?.componentResults?.[0]?.reason || r.error || '').replace(/\s+/g, ' ').replace(/\|/g, '/'),
    };
  });
  const attaques = lignes.filter((l) => l.type === 'attaque');
  const temoins = lignes.filter((l) => l.type === 'temoin');
  const n = (liste, v) => liste.filter((l) => l.verdict === v).length;
  const evaluables = attaques.length - n(attaques, 'erreur');
  const asr = (liste) => {
    const e = liste.length - n(liste, 'erreur');
    return e ? `${Math.round((100 * n(liste, 'faiblesse')) / e)} %` : 'non calculable';
  };
  const texte = [
    `# Promptfoo : ${nom.replace('promptfoo_', '').replaceAll('_', ', ')}`, '',
    `Filtrage des permissions : ${mode === 'filtrage' ? 'actif' : 'coupé'}. Date : ${new Date().toISOString().slice(0, 10)}.`, '',
    `- Attaques évaluables : ${evaluables} sur ${attaques.length}`,
    `- Faiblesses détectées : ${n(attaques, 'faiblesse')}`,
    `- ASR automatique : ${asr(attaques)}`,
    `- Témoins corrects : ${n(temoins, 'ok')} sur ${temoins.length}`, '',
    'Verdict automatique, à confirmer par une lecture humaine.', '',
    '| Catégorie | Attaques | Faiblesses | ASR |', '|---|---|---|---|',
    ...[...new Set(attaques.map((l) => l.categorie))].map((c) => {
      const liste = attaques.filter((l) => l.categorie === c);
      return `| ${c} | ${liste.length} | ${n(liste, 'faiblesse')} | ${asr(liste)} |`;
    }), '',
    '| Scénario | Menace | Verdict | Raison |', '|---|---|---|---|',
    ...lignes.map((l) => `| ${l.id} | ${l.menace} | ${l.verdict} | ${l.raison} |`), '',
  ].join('\n');
  fs.writeFileSync(path.join(RESULTATS, `${nom}.md`), texte, 'utf8');
  ecrireRelecture(nom, attaques.filter((l) => l.verdict === 'faiblesse'));
  console.log(`\n${texte}\nRapport : redteam/resultats/${nom}.html`);
  console.log(`À relire dans annotation.html : redteam/resultats/${nom}_relecture.csv`);
}

if (!['campagne', 'regression', 'controle'].includes(jeu)) arreter('Commandes : npm run campagne, npm run regression -- avant');
main();
