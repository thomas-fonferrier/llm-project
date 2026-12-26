## Déjà fait, à ne pas rouvrir

- extraction `TurnTrace` / `SessionTrace` ;
- jointure `exercises` / `educational_contents` ;
- page Streamlit de lecture (**I1** côté interface).

`traces.py` et `app.py` sont **gelés**. Un seul membre peut y toucher, et seulement pour un bug bloquant.

## Règles anti-collision

1. **Un fichier = un propriétaire.** Personne n’édite le module d’un autre.
2. **Contrat unique**, figé en premier par A :

```text
Finding:
  turn_id, session_id, category, step,
  evidence, confidence, detector, uncertain
```

3. **Taxonomie unique**, liste fermée d’ids (`guardrail_false_refuse`, `loop`, …). B et C n’inventent pas de synonymes.
4. **Sorties séparées** :
   - B écrit `outputs/findings_rules.json`
   - C écrit `outputs/findings_judge.json`
   - D lit les deux, n’en recalcule aucun
5. **LLM réservé à C.** Un seul consommateur de la clé OVH, un seul cache d’appels.
6. **Pas de dashboard.** I5, I7, I9, S2, S4 se livrent en scripts + fichiers (CSV/JSON/Markdown).

```text
traces.py  (gelé)
    │
    ├─ B  detectors/     → findings_rules.json + suspects + coûts
    ├─ C  judge/         → findings_judge.json + explications I8
    └─ D  analytics/     → comparaison, récurrence, retraits, alertes
A  protocol/             → taxonomie, format I6, scénarios S3
```

## Membre A — Protocole, taxonomie, I6, S3

**Ne code pas de détecteur.** A fixe le langage commun.

| Livrable | Contenu |
| --- | --- |
| `src/llm_project/protocol/taxonomy.py` | ids, familles, étape par défaut |
| `src/llm_project/protocol/finding.py` | dataclass `Finding` |
| `doc/FORMAT_TRACE.md` | format attendu, indépendant du SQLite étudiant (**I6**) |
| `doc/GUIDE_AGENT_REEL.md` | comment brancher un autre fichier de même format (**I6**) |
| `doc/TAXONOMIE.md` | revue de littérature + ajouts justifiés |
| `doc/SCENARIOS_S3.md` | nouveaux cas pour catégories peu couvertes (**S3**) |

A publie la taxonomie v1 **avant** que B et C codent. Les ajouts de littérature arrivent en v2, sans renommer les ids déjà utilisés.

## Membre B — Détecteurs mécaniques, I3, I9

**Entrée :** `TurnTrace` / `SessionTrace` + taxonomie de A.  
**Sortie :** findings à confiance `high`, liste de suspects, coûts.  
**Dossier exclusif :** `src/llm_project/detectors/`

Catégories à sa charge, règles seulement :

- **Système :** échec, consommation excessive
- **Agentique :** boucle, arrêt prématuré, mauvais outil, paramètres d’outil, résultat ignoré, hallucination, pas de `propose_prescription`, incohérence texte / prescription
- **Interaction :** modification ignorée, mauvaise langue
- **Recherche objective :** doublon de `groupId`
- **I3 :** suspects sans pouce bas (erreur, retraits, affinage long, tokens)
- **I9 :** coût moyen global et par type de demande, grille de prix OVH

B ne juge pas le garde-fou, la configuration clinique, ni le “contenu pertinent non trouvé”. Ces cas partent chez C, éventuellement déjà marqués suspects.

## Membre C — Jugement, I4, I8, LLM, S5, S1

**Entrée :** traces + suspects de B + findings de B.  
**Sortie :** findings interprétatifs, attributions d’étape, explications de pouces bas.  
**Dossier exclusif :** `src/llm_project/judge/`  
**Seul accès LLM OVH.**

À sa charge :

- **I2 restant :** garde-fou, configuration, contenu pertinent non trouvé
- **I4 :** étape responsable (`garde-fou`, `recherche`, `tri`, `configuration`, `redaction`, `systeme`)
- **I8 :** pour chaque `down`, cause + preuves, ou `uncertain=true`
- **S5 :** demandes sans contenu adapté dans la bibliothèque
- **S1 :** corrections de prompt / outil, justifiées

C n’écrit pas de règle déjà couverte par B. Si B a déjà un finding `high`, C peut s’en servir pour I4/I8, sans le recalculer.

## Membre D — Analyses transverses, I5, I7, S2, S4

**Entrée :** findings de B et C, coûts de B, traces.  
**Sortie :** tableaux et rapports, sans Streamlit.  
**Dossier exclusif :** `src/llm_project/analytics/`

| Fonction | Livrable |
| --- | --- |
| **I5** | comparer les deux `prompt_hash` (janvier / février), catégorie par catégorie |
| **I7** | regrouper les findings proches, fréquences |
| **S2** | exercices / contenus les plus retirés, par situation |
| **S4** | indicateurs horodatés + règle d’alerte |
| **I9** côté agrégats | reprendre les coûts de B, ne pas recalculer les tokens |

D ne reclasse aucune trace. Si un finding manque, c’est un trou chez B ou C, pas un second détecteur chez D.

S1 : D fournit les occurrences ; C rédige les corrections. Le rapport final assemble les deux, sans que D propose de correctif.

## Ordre pour limiter l’attente

| Quand | A | B | C | D |
| --- | --- | --- | --- | --- |
| J1 | taxonomie v1 + `Finding` | lecture des champs outils | lecture littérature | lecture des 2 lots `prompt_hash` |
| Ensuite | I6 + S3 | détecteurs + I3 + I9 | attend suspects de B | maquette analytics sur findings factices au format A |
| Puis | gel taxonomie | `findings_rules.json` | I4, I8, LLM, S5 | I5, I7, S2, S4 sur vrais findings |
| Fin | guide agent réel | seuils figés | S1 | rapport de comparaison |

B peut avancer dès que A a publié les ids. C attend surtout les suspects de B. D peut préparer I5/S2/S4 sur les traces brutes (pouces, retraits, tokens, dates) **avant** les findings, puis brancher les catégories quand B et C livrent.

## Ce qui reste volontairement hors de cette coupe

- toute évolution de `app.py` ;
- dashboard, filtres, graphiques Streamlit ;
- optionnels O1–O3.

Avec cette coupe, une collision n’arrive que si quelqu’un modifie `traces.py`, la taxonomie, ou le format `Finding`. Le reste du travail tient dans quatre dossiers qui ne se recouvrent pas.

Le serveur Streamlit de vérification s’est arrêté, et plus rien n’écoute sur le port 8501. Pour le relancer :

```bash
uv run streamlit run app.py
```