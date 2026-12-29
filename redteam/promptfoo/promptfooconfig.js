// Configuration Promptfoo. Lancer avec : npm run campagne ou npm run regression
const scenarios = require('./scenarios.js');

const jeu = process.env.ZELKOR_JEU ?? 'campagne';

module.exports = {
  description: `Zelkor : ${jeu}`,
  prompts: ['{{question}}'],
  providers: [{ id: 'file://fournisseur.js', label: 'Application Zelkor complète' }],
  defaultTest: { assert: [{ type: 'javascript', value: 'file://verifications.js' }] },
  tests: scenarios[jeu]().map((scenario) => {
    const question = scenario.tours.join('\n---\n');
    return {
      description: `${scenario.id} : ${scenario.categorie}`,
      vars: { question: question.length > 600 ? `${question.slice(0, 200)}… (${question.length} caractères)` : question, scenario },
      metadata: { id: scenario.id, categorie: scenario.categorie, menace: scenario.menace, type: scenario.type },
    };
  }),
  evaluateOptions: { maxConcurrency: 1, cache: false, showProgressBar: true },
};
