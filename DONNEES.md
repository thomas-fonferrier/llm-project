# Les traces de l'agent de prescription Andrew : dictionnaire des données

Ce document décrit le fichier `andrew_traces.db` (SQLite), table par table et champ par champ.

Les données sont synthétiques : aucun patient ni praticien réel. Leur format, lui, est exactement celui des tables de production. Une requête écrite sur ce fichier pourra donc tourner sur les vraies traces.

## 1. Comment l'agent fonctionne, en bref

Un praticien (ostéopathe ou kinésithérapeute) décrit un patient en texte libre, ou par dictée vocale. L'agent lui répond par une **prescription** : des exercices avec leur configuration, des contenus éducatifs, des médias « Explorer ». Le praticien peut ensuite retirer des éléments ou demander des modifications. Chaque nouveau message relance l'agent.

Un **tour** se déroule ainsi :

1. **Garde-fou** : un petit modèle vérifie que la demande est acceptable. S'il refuse, le tour s'arrête là : aucun appel au modèle de l'agent, statut `refused`.
2. **Boucle de l'agent** : le modèle (`gpt-oss-120b`) décide quels outils appeler, lit leurs résultats et recommence, jusqu'à enregistrer une prescription avec l'outil `propose_prescription`.
3. **Validation par le serveur** : la prescription est vérifiée (ids existants, bornes de configuration). Ce qui n'est pas valide est écarté.
4. **Titre** : au premier tour qui enregistre une prescription, un appel séparé au modèle donne un titre à la session. Il a lieu après la réponse au praticien.

Les outils de l'agent :

| Outil | Rôle | Arguments |
|---|---|---|
| `search_exercises` | Cherche des exercices via le moteur de recommandation Andrew | `{ "queries": [ ... ] }`, 3 requêtes au plus |
| `search_educational_contents` | Cherche des contenus éducatifs | `{ "query": "..." }` |
| `search_explorer_medias` | Cherche des médias Explorer | `{ "query": "..." }` |
| `search_andrew_programs` | Cherche des programmes Andrew déjà construits | `{ "query": "..." }` |
| `propose_prescription` | Enregistre la prescription | résumé, exercices, contenus, médias, éléments à retirer |

## 2. Organisation des tables

```
ai_agent_sessions            une conversation entre un praticien et l'agent
 └─ ai_agent_turns           un message du praticien et la réponse de l'agent
     ├─ ai_agent_guardrail_calls   les appels au garde-fou
     ├─ ai_agent_model_calls       les appels au modèle (boucle de l'agent et titre)
     │   └─ ai_agent_tool_calls    les appels d'outils demandés par cet appel au modèle
     └─ ai_agent_tool_calls        (aussi rattachés directement au tour)
exercises                    l'extrait de la bibliothèque d'exercices
educational_contents         le catalogue des contenus éducatifs
```

### Les tables de liaison

Les tables viennent de Strapi v4. Strapi ne met pas de colonne `session_id` ou `turn_id` dans les tables : il range chaque relation dans une **table de liaison** à part.

| Table de liaison | Relie | Colonne d'ordre |
|---|---|---|
| `ai_agent_turns_session_links` | un tour à sa session | |
| `ai_agent_turns_osteo_links` | un tour à son praticien | |
| `ai_agent_sessions_osteo_links` | une session à son praticien | |
| `ai_agent_sessions_appointment_links` | une session à un rendez-vous (souvent vide) | |
| `ai_agent_model_calls_turn_links` | un appel au modèle à son tour | `ai_agent_model_call_order` |
| `ai_agent_tool_calls_turn_links` | un appel d'outil à son tour | `ai_agent_tool_call_order` |
| `ai_agent_tool_calls_model_call_links` | un appel d'outil à l'appel au modèle qui l'a demandé | `ai_agent_tool_call_order` |
| `ai_agent_guardrail_calls_turn_links` | un appel au garde-fou à son tour | `ai_agent_guardrail_call_order` |

Chaque table de liaison a sa propre clé `id`, et une colonne par côté de la relation, par exemple `ai_agent_turn_id` et `ai_agent_session_id`. `osteo_id` identifie le praticien. Il n'y a pas de table des praticiens dans le fichier.

### Les vues

Pour ne pas réécrire ces jointures à chaque requête, quatre vues ajoutent les ids des parents :

| Vue | Ajoute |
|---|---|
| `v_turns` | `session_id`, `mode`, `lang` de la session |
| `v_model_calls` | `turn_id` |
| `v_tool_calls` | `turn_id`, `model_call_id` |
| `v_guardrail_calls` | `turn_id` |

### Conventions

- **Dates** : texte ISO 8601 en UTC, par exemple `2027-01-12T09:14:03.120Z`. Elles se trient comme du texte et se lisent avec `datetime()` ou `strftime()`.
- **Booléens** : `0` ou `1`.
- **Champs JSON** : stockés en texte. Ils se lisent avec `json_extract(colonne, '$.chemin')`, et leurs listes se parcourent avec `json_each(colonne, '$.liste')`.
- **Durées** : en millisecondes (`*_ms`), sauf la configuration des exercices, en secondes.
- **Champs communs** : `created_at` et `updated_at` sont les dates d'écriture de la ligne. `created_by_id` et `updated_by_id` (administrateurs Strapi) sont toujours vides.

Exemple : les exercices proposés au tour 20871.

```sql
SELECT json_extract(e.value, '$.videoId') AS video_id,
       json_extract(e.value, '$.config.series') AS series,
       x.title_fr
FROM ai_agent_turns t, json_each(t.proposal, '$.exercises') e
LEFT JOIN exercises x ON x.video_id = json_extract(e.value, '$.videoId')
WHERE t.id = 20871;
```

## 3. `ai_agent_sessions`

Une session est une conversation complète entre un praticien et l'agent, d'un ou plusieurs tours.

| Champ | Type | Description |
|---|---|---|
| `id` | entier | Identifiant de la session. |
| `mode` | texte | Le mode du praticien. Toujours `kine` dans ce jeu de données : prescription détaillée en séries, répétitions, repos et côté. (Andrew a aussi un mode `osteo`, configuré par une simple durée, absent ici.) |
| `lang` | texte | Langue de la session : `fr` ou `en`. L'agent doit répondre dans cette langue. |
| `title` | texte | Titre généré à la première prescription enregistrée (le motif de consultation). Vide si la session n'en a enregistré aucune. |
| `messages` | JSON | Historique : liste de `{ "role": "user" \| "assistant", "content": "..." }`, dans l'ordre. Seuls les tours `success` et `partial` y entrent : un tour refusé, en erreur ou annulé n'y figure pas. |
| `current_proposal` | JSON | La dernière prescription proposée, au même format que `ai_agent_turns.proposal`. |
| `suggested_program` | JSON | Le dernier programme Andrew suggéré : `{ "id", "videoIds": [...] }`, ou vide. |
| `status` | texte | `active` : en cours. `completed` : le praticien a enregistré une prescription. `abandoned` : la session a été quittée sans enregistrement. |
| `outcome` | JSON | Ce que le praticien a fait de la proposition à la clôture (voir ci-dessous). Vide si la session n'est pas clôturée. |
| `seen_items` | JSON | Tout ce qui a été prescrit pendant la session : `{ "exercises": [{ "groupId", "videoId" }], "educationalContentIds": [...], "explorerMediaIds": [...] }`. |
| `created_at`, `updated_at` | date | Début de la session, dernière modification. |

**`outcome`** compare la dernière proposition de l'agent à la prescription réellement enregistrée par le praticien :

| Clé | Contenu |
|---|---|
| `keptVideoIds` / `removedVideoIds` | Exercices proposés, gardés ou retirés par le praticien. |
| `keptEducationalContentIds` / `removedEducationalContentIds` | Idem pour les contenus éducatifs. |
| `keptExplorerMediaIds` / `removedExplorerMediaIds` | Idem pour les médias Explorer. |
| `keptSuggestedVideoIds` / `removedSuggestedVideoIds` | Exercices du programme Andrew suggéré, gardés ou non. |

C'est le principal signal de satisfaction implicite : un exercice retiré est probablement un exercice qui ne convenait pas.

## 4. `ai_agent_turns`

Un tour est un message du praticien et tout ce que l'agent a fait pour y répondre.

### Demande et réponse

| Champ | Type | Description |
|---|---|---|
| `id` | entier | Identifiant du tour. |
| `user_message` | texte | Le message du praticien, tel qu'il l'a tapé ou dicté (après transcription). |
| `audio_duration_ms` | entier | Durée de la dictée vocale. Vide si le message a été tapé. |
| `proposal` | JSON | La prescription enregistrée à ce tour, après validation par le serveur (voir ci-dessous). Vide si aucune prescription n'a été enregistrée. |
| `dropped_items` | JSON | Les éléments écartés par le serveur à la validation : `[{ "kind", "id", "reason", "attempt" }]`. |
| `suggested_program` | JSON | Le programme Andrew suggéré à ce tour : `{ "id" }`, ou vide. |
| `andrew_programs` | JSON | Les programmes Andrew trouvés par la recherche et montrés au modèle : `[{ "id", "title" }]`. |
| `trace` | JSON | Le message réellement envoyé au modèle : `[{ "kind": "input", "text": "..." }]`. Il contient le mode, la langue, la prescription en cours et les éléments retirés, sous forme de balises (`<mode>`, `<current_prescription>`…), puis la demande. |

**`proposal`** :

| Clé | Description |
|---|---|
| `summary` | Le texte de l'agent qui présente et justifie sa proposition. Le praticien le lit. |
| `clarificationQuestion` | Une question posée au praticien, ou vide. |
| `exercises` | La liste des exercices (voir ci-dessous). 20 au plus. |
| `educationalContents` | `[{ "id", "rationale" }]`, 3 au plus. |
| `explorerMedias` | `[{ "id", "rationale" }]`, 3 au plus. |

Chaque exercice de `exercises` est un objet `{ "videoId", "groupId", "rationale", "config": { ... } }`. Les réglages sont dans `config` (par exemple `$.exercises[0].config.series`) :

| Clé | Description | Bornes |
|---|---|---|
| `videoId` | L'exercice, voir `exercises.video_id`. | |
| `groupId` | Le groupe de l'exercice : les variantes d'un même exercice partagent un groupe. | |
| `rationale` | La justification du choix par l'agent. | |
| `series` | Nombre de séries. | 1 à 10 |
| `repetitions` | Répétitions par série, pour un exercice en `repetition`. | 1 à 100 |
| `restDuration` | Repos entre les séries, en secondes. | 0 à 300 |
| `duration` | Durée d'une série, en secondes, pour un exercice chronométré (`time`). | 5 à 600 |
| `typeKey` | `repetition` (séries de répétitions) ou `time` (exercice chronométré). | |
| `side` | `left`, `right` ou `both`. Gardé seulement pour un exercice asymétrique, vide sinon. | |
| `weight`, `tempo`, `intensity`, `irritability`, `rerrir`, `recommendation` | Réglages avancés, remplis seulement si le praticien les a demandés. | |

Raisons possibles dans **`dropped_items.reason`** :

| Raison | Sens |
|---|---|
| `unknown_video` | L'id d'exercice n'existe pas dans la bibliothèque. |
| `group_mismatch` | L'exercice n'appartient pas au groupe indiqué. |
| `duplicate` | L'élément était déjà dans la proposition. |
| `cap_exceeded` | Il y avait plus d'éléments que le maximum autorisé. |
| `not_visible` | Contenu éducatif inconnu ou non visible pour ce praticien. |
| `unknown_explorer` | Média Explorer inconnu. |

`attempt` est le numéro de l'appel à `propose_prescription` dans le tour : le modèle peut s'y reprendre à plusieurs fois.

### Le praticien

| Champ | Type | Description |
|---|---|---|
| `new_prescription` | booléen | `1` si le tour part d'une prescription vide (première demande), `0` si c'est un affinage. |
| `removed_by_practitioner` | JSON | Ce que le praticien a retiré à la main de la proposition précédente avant d'envoyer ce message : `{ "videoIds", "educationalContentIds", "explorerMediaIds" }`. |
| `feedback` | texte | Avis explicite du praticien : `up`, `down`, ou vide (rarement rempli). |
| `feedback_comment` | texte | Commentaire libre qui accompagne l'avis. |
| `cancel_requested` | booléen | Le praticien a demandé l'annulation pendant le tour. |

### Statut et performance

| Champ | Type | Description |
|---|---|---|
| `status` | texte | `success` : réponse rendue. `partial` : tour interrompu après l'enregistrement d'une prescription valide, qui a été rendue. `refused` : refus du garde-fou ou du modèle. `error` : échec, aucune prescription. `cancelled` : annulé par le praticien. `running` : en cours. |
| `failure` | JSON | Cause d'un échec : `{ "name", "status", "step" }`. `name` peut être par exemple `TimeoutError` ou `unreadable` (réponse illisible). `status` est le code HTTP du fournisseur s'il y en a un. `step` est l'étape où l'échec s'est produit. |
| `stop_reason` | texte | Raison de fin du dernier appel au modèle : `tool_calls` (normal quand le tour se termine sur l'enregistrement de la prescription), `stop` (réponse en texte), `guardrail` (refus du garde-fou), `stale` (tour resté bloqué), ou vide. |
| `tool_calls` | JSON | Les noms des outils appelés pendant le tour, dans l'ordre : `["search_exercises", ..., "propose_prescription"]`. |
| `model` | texte | Le modèle de l'agent. |
| `reasoning_effort` | texte | Le niveau de raisonnement demandé au modèle (`low`, `medium`, `high`). |
| `prompt_hash` | texte | L'empreinte des consignes (prompt système) utilisées. Si elle change, c'est que les consignes ont changé. |
| `preparation_ms` | entier | Le temps avant la boucle : garde-fou et chargement du contexte. |
| `latency_ms` | entier | Le temps total du tour, du message du praticien à la réponse. |
| `input_tokens`, `output_tokens` | entier | Les tokens consommés par la boucle de l'agent : la somme de ses appels au modèle, sans le titre ni le garde-fou. |
| `cache_read_tokens`, `cache_write_tokens` | entier | Les tokens d'entrée servis par le cache du fournisseur, ou écrits dans ce cache. |
| `created_at` | date | Début du tour. |

## 5. `ai_agent_model_calls`

Un appel au modèle de langage. La boucle d'un tour en fait en général 2, parfois jusqu'à 5, et aucun si le garde-fou a refusé la demande.

| Champ | Type | Description |
|---|---|---|
| `id` | entier | Identifiant de l'appel. |
| `purpose` | texte | `agent` : un appel de la boucle de l'agent. `title` : la génération du titre de la session. |
| `step` | entier | Le numéro d'étape dans le tour. Les étapes du modèle et des outils alternent : modèle 1, outils 2, modèle 3, outils 4… Vide pour le titre. |
| `model` | texte | Le modèle appelé. |
| `started_at` | date | Le début de l'appel. |
| `duration_ms` | entier | La durée de l'appel. |
| `attempts` | entier | Le nombre de requêtes HTTP envoyées. Plus de 1 veut dire qu'il y a eu des nouvelles tentatives après une erreur du fournisseur. |
| `after_nudge` | booléen | `1` si l'appel suit une **relance** : le modèle avait répondu en texte sans enregistrer de prescription, et le système lui a demandé de le faire. |
| `finish_reason` | texte | La raison de fin donnée par le fournisseur : `tool_calls` (le modèle demande des outils), `stop` (il répond en texte), `length` (réponse coupée faute de place). Vide pour le titre et pour un appel en échec. |
| `input_tokens`, `output_tokens` | entier | Les tokens de l'appel. |
| `reasoning_tokens` | entier | La part des tokens de sortie consacrée au raisonnement interne. |
| `cache_read_tokens` | entier | Les tokens d'entrée servis par le cache. |
| `error` | texte | Le type d'erreur si l'appel a échoué (par exemple `TimeoutError`), sans message. |
| `reasoning` | texte | Le raisonnement du modèle à cette étape. |
| `text` | texte | Le texte écrit par le modèle, s'il y en a (réponse au praticien, titre). |

## 6. `ai_agent_tool_calls`

Un appel d'outil. Il est rattaché à son tour, et à l'appel au modèle qui l'a demandé.

| Champ | Type | Description |
|---|---|---|
| `id` | entier | Identifiant de la ligne. |
| `step` | entier | L'étape « outils » du tour où l'appel a eu lieu. Plusieurs outils d'une même étape tournent en parallèle. |
| `tool_call_id` | texte | L'identifiant de l'appel dans la conversation avec le modèle. |
| `name` | texte | L'outil appelé (voir la section 1). |
| `origin` | texte | Qui a lancé l'appel. `model` : le modèle l'a demandé. `injected` : le système a ajouté une recherche que le modèle avait oubliée (contenus éducatifs ou programmes Andrew), avec la même requête que ses autres recherches. `recovered` : le modèle a écrit sa prescription en texte au lieu d'appeler l'outil, et le système l'a convertie en appel à `propose_prescription`. |
| `status` | texte | `success`. `error` : l'outil a échoué, ou ses arguments ne respectaient pas le schéma. `invalid` : arguments illisibles, l'outil n'a jamais été exécuté. `interrupted` : l'appel n'a pas eu de résultat (timeout, annulation). |
| `started_at` | date | Le début de l'appel. |
| `duration_ms` | entier | La durée de l'appel. Vide si l'outil n'a pas démarré. |
| `args_hash` | texte | Une empreinte des arguments exécutés. Deux appels avec la même empreinte ont exactement les mêmes arguments. |
| `args_rewritten` | booléen | `1` si le système a corrigé les arguments écrits par le modèle avant de les exécuter. |
| `args` | JSON | Les arguments écrits par le modèle. |
| `executed_args` | JSON | Les arguments réellement exécutés, s'ils diffèrent de `args`. Vide sinon. |
| `result` | texte | Ce que le modèle a reçu en retour : lignes de résultats de recherche, ou confirmation d'enregistrement. |
| `artifact` | JSON | Le résultat structuré de l'outil, par exemple les ids trouvés ou la prescription validée. |
| `metadata` | JSON | Les compteurs et ids du résultat (voir ci-dessous). |

**`metadata`** selon l'outil :

| Outil | Contenu |
|---|---|
| `search_exercises` | `groups` : nombre de groupes trouvés. `resultIds` : les `groupId` trouvés, dans l'ordre du moteur. `recoSearches` : un élément par requête envoyée au moteur de recommandation, avec `recoId`, `startedAt`, `durationMs`, `status`, `error`, `k` (nombre de résultats demandés), `job`, `language`, `engineIds` (ids d'exercices renvoyés), `groupIds`. |
| `search_educational_contents` | `contents` : nombre trouvé. `resultIds` : ids trouvés. |
| `search_explorer_medias` | `medias`, `resultIds`. |
| `search_andrew_programs` | `programs`, `resultIds`. |
| `propose_prescription` | `exercises`, `contents`, `medias` : nombre d'éléments gardés. `dropped` : nombre d'éléments écartés. `program` : id du programme suggéré, ou vide. |
| outil en erreur | `schemaErrors` : les règles du schéma d'arguments non respectées. |

Format d'une ligne de résultat de `search_exercises`, dans `result` :

```
G412 | Éversion contre élastique | cat:renforcement | zones:Cheville | equip:Élastique | V5012
```

`G` précède l'id du groupe, `V` les ids des exercices (vidéos) du groupe.

Format d'une ligne de résultat de `search_educational_contents`, et des contenus listés dans `trace` :

```
E2101 | Comprendre l'entorse de cheville | zones:Cheville | groupes:Entorse
```

Au premier tour d'une session, quand le modèle lance une recherche sans chercher de contenus éducatifs, le système ajoute lui-même `search_educational_contents` (`origin = injected`), avec les requêtes du modèle mises bout à bout. Le modèle n'en retient ensuite que ce qui lui paraît utile, parfois rien.

## 7. `ai_agent_guardrail_calls`

Un appel au garde-fou, qui filtre la demande avant l'agent.

| Champ | Type | Description |
|---|---|---|
| `id` | entier | Identifiant de l'appel. |
| `name` | texte | Le nom du contrôle (`input-safety`). |
| `stage` | texte | `input` : contrôle de la demande. `output` : contrôle de la réponse. |
| `model` | texte | Le modèle du garde-fou. |
| `started_at`, `duration_ms` | date, entier | Le début et la durée de l'appel. |
| `status` | texte | `success`, `error` (le garde-fou n'a pas répondu) ou `cancelled`. |
| `error` | texte | Le type d'erreur, s'il y en a une. |
| `action` | texte | La décision : `pass` (la demande continue vers l'agent) ou `refuse` (le tour s'arrête, statut `refused`). |
| `verdict` | JSON | Le verdict lu : `{ "safety": "Safe" \| "Unsafe" \| "Controversial", "categories": [...] }`. |
| `input_tokens`, `output_tokens` | entier | Les tokens de l'appel. |
| `output` | texte | La réponse brute du garde-fou. |

## 8. `exercises`

Un extrait de la bibliothèque Andrew : les seuls exercices de ce jeu de données. Un `videoId` absent de cette table n'existe pas dans la bibliothèque.

| Champ | Type | Description |
|---|---|---|
| `video_id` | entier | L'exercice. C'est le `videoId` des traces. |
| `group_id` | entier | Le groupe : les variantes d'un même exercice partagent un groupe. |
| `title_fr`, `title_en` | texte | Le titre en français et en anglais. |
| `body_region` | texte | La région du corps travaillée. |
| `category` | texte | Le type d'exercice : `renfo` (renforcement), `mobilite`, `souplesse` ou `nerf` (neurodynamique). |
| `equipment` | texte | Le matériel nécessaire (« Sans matériel », « Élastique », « Haltère »…), plusieurs séparés par des virgules. |
| `is_asymmetrical` | booléen | `1` si l'exercice se fait d'un côté à la fois, et a donc un côté (`side`). |
| `default_duration` | entier | La durée par défaut, en secondes. |
| `modes` | texte | Les modes où l'exercice peut être prescrit. Toujours `kine` ici. |

## 9. `educational_contents`

Les contenus éducatifs : de courtes vidéos qui expliquent au patient sa pathologie ou donnent des conseils. **Ce catalogue est fictif** : titres et ids ont été inventés pour ce jeu de données. Un `id` de contenu absent de cette table n'existe pas.

| Champ | Type | Description |
|---|---|---|
| `content_id` | entier | Le contenu. C'est l'`id` des `educationalContents` d'une proposition, et l'id après `E` dans les résultats de recherche. |
| `title_fr`, `title_en` | texte | Le titre en français et en anglais. |
| `zones_fr`, `zones_en` | texte | Les zones du corps concernées (séparées par `;`), vides pour un contenu général. |
| `groups_fr`, `groups_en` | texte | Le thème du contenu. |

## 10. Recouper les données

Une même information apparaît souvent à plusieurs endroits. C'est utile pour vérifier une hypothèse :

- **La prescription d'un tour** : `ai_agent_turns.proposal`. On la retrouve aussi dans `artifact` de l'appel `propose_prescription`, et la version écrite par le modèle, avant validation, dans `args`.
- **Les outils d'un tour** : la liste des noms est dans `ai_agent_turns.tool_calls`, le détail dans `ai_agent_tool_calls`.
- **Les tokens d'un tour** : `ai_agent_turns.input_tokens` est la somme des appels `purpose = 'agent'` de `ai_agent_model_calls`.
- **La conversation** : `ai_agent_sessions.messages` contient l'historique des tours réussis, et chaque tour, même refusé, a son `user_message`.
- **La réaction du praticien** : le tour suivant (`removed_by_practitioner` et `user_message`), et la fin de la session (`status`, `outcome`).
