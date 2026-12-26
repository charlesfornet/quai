/**
 * Réveille Quai dès qu'un mail arrive à l'adresse +quai. À coller dans script.google.com, avec le compte de la boîte.
 *
 * 1. Paramètres du projet, Propriétés du script : ajouter JETON (jeton GitHub limité au dépôt quai, droit « Actions : écriture »).
 * 2. Choisir « installer » dans la barre du haut, cliquer sur Exécuter, accepter.
 *
 * Ce script ne lit que la liste des messages envoyés à +quai. Il n'envoie, ne supprime et ne transmet aucun mail à GitHub :
 * il dit seulement « il y a du nouveau ».
 */
const DEPOT = 'charlesfornet/quai';

function installer() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  reveillerQuai(true);
  ScriptApp.newTrigger('verifier').timeBased().everyMinutes(1).create();
  console.log('Installé. Quai a été réveillé une première fois, et la boîte sera regardée chaque minute.');
}

function verifier() {
  const memoire = PropertiesService.getScriptProperties();
  const dernier = Number(memoire.getProperty('DERNIER') || 0);
  const recent = plusRecent();
  if (recent <= dernier) return;
  reveillerQuai(false);
  memoire.setProperty('DERNIER', String(recent)); // noté seulement si GitHub a répondu oui
}

function plusRecent() {
  const adresse = Session.getEffectiveUser().getEmail().toLowerCase().replace(/(\+[^@]*)?@/, '+quai@');
  let max = 0;
  GmailApp.search('to:' + adresse + ' newer_than:2d', 0, 5).forEach(fil => fil.getMessages().forEach(m => {
    if ((m.getTo() + ',' + m.getCc()).toLowerCase().includes(adresse)) max = Math.max(max, m.getDate().getTime());
  }));
  return max;
}

function reveillerQuai(premier) {
  const memoire = PropertiesService.getScriptProperties();
  const jeton = memoire.getProperty('JETON');
  if (!jeton) throw new Error('Il manque la propriété JETON (Paramètres du projet, Propriétés du script).');
  const r = UrlFetchApp.fetch('https://api.github.com/repos/' + DEPOT + '/actions/workflows/quai.yml/dispatches', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + jeton.trim(), Accept: 'application/vnd.github+json' },
    payload: JSON.stringify({ ref: 'main' }),
  });
  const code = r.getResponseCode();
  if (code < 200 || code > 299) throw new Error('GitHub refuse (code ' + code + '). 401 ou 403 : jeton faux ou sans le droit Actions. 404 : jeton sans accès au dépôt quai.');
  if (premier) memoire.setProperty('DERNIER', String(plusRecent()));
}
