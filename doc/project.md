---
repartition:
  - groupe: A
    eleves: 4
  - groupe: B
    eleves: 4
---

## 1. Le projet
 
| | |
| --- | --- |
| Titre | Andrew Trace Analysis |
| Rendu final | Repo + dossier de conception + présentation orale |
 
## 2. Besoins du client
 
- **Problème :** la qualité de l'agent n'est connue que par le pouce haut ou bas des praticiens. Ce signal indique si une réponse convient, mais pas pourquoi ni à quelle étape elle a échoué : mauvaise recherche, mauvais tri, mauvaise configuration, mauvaise rédaction. Les traces (appels d'outils, éléments retirés, échanges d'affinage) ne sont pas exploitées. On ne sait donc pas quelle partie de l'agent corriger : prompt système, outil ou données.
- **Objectif :** concevoir un protocole d'évaluation de traces, éprouvé sur un jeu de données synthétiques, puis applicable tel quel aux traces d'un agent réel. Le protocole permet de repérer les défaillances, de les rattacher à leur cause et de proposer des corrections ciblées.
 
### Le jeu de données synthétiques de traces
 
Les étudiants n'interagissent pas avec l'agent. Ils travaillent sur un jeu de données de traces déjà générées, identiques à ce que produirait l'agent en fonctionnement : messages système, utilisateur et assistant, appels d'outils et leurs résultats. Des erreurs de la taxonomie y sont injectées volontairement. Il est aussi composé de cas légitimes. Chaque trace est accompagnée de la liste des erreurs qu'elle contient. Cette vérité terrain sert à évaluer le protocole et reste masquée aux étudiants pendant l'évaluation finale.
 
## 3. Les utilisateurs
 
| Utilisateur | Ce qu'il doit pouvoir faire (résumé) |
| --- | --- |
| Administrateur Andrew | Appliquer le protocole aux traces de l'agent, comprendre ses défaillances, identifier des pistes d'amélioration, responsabiliser par la traçabilité |
 
## 4. Les fonctionnalités attendues
 
### La taxonomie d'erreurs
 
- **Garde-fou**
  - Demande inappropriée acceptée : demande hors rééducation traitée normalement
  - Refus à tort : demande clinique légitime bloquée
- **Configuration**
  - Paramètres incohérents : séries, répétitions ou repos inadaptés à l'objectif
  - Volume inadapté : 90 minutes pour un programme quotidien
  - Contexte non respecté : matériel de salle pour un programme à domicile
- **Recherche**
  - Contenu pertinent non trouvé : contenu adapté présent dans la bibliothèque mais non proposé
  - Doublons : deux variantes quasi identiques du même exercice
- **Interaction**
  - Demande de modification non prise en compte : un élément retiré revient
  - Mauvaise langue : réponse en anglais à une demande en français
- **Comportement agentique**
  - Boucle : le même outil est rappelé avec les mêmes paramètres sans progrès
  - Arrêt prématuré : proposition rédigée sans avoir cherché, ou après une seule recherche infructueuse
  - Mauvais outil : recherche d'exercices alors que la demande porte sur un contenu éducatif
  - Paramètres d'outil erronés : requête vide, trop large ou hors sujet
  - Résultat d'outil ignoré : un contenu trouvé n'est pas repris dans la proposition
  - Hallucination : exercice, contenu ou identifiant absent de la bibliothèque
  - Proposition jamais finalisée : aucun appel à `propose_prescription`
  - Incohérence entre texte et prescription : le message annonce un exercice absent de la prescription
- **Système**
  - Échec : erreur d'outil, appel mal formé
  - Consommation excessive : nombre de tours ou de tokens anormalement élevé
 
**État de la littérature sur les échecs agentiques :** cette taxonomie est un point de départ, pas une liste fermée. Les étudiants mènent une revue de la littérature sur les modes d'échec des agents LLM (articles de recherche, taxonomies publiées…). Ils la complètent ensuite avec les catégories pertinentes pour Andrew, en citant leurs sources et en justifiant chaque ajout.
 
### Priorité
 
**Attendus par priorité :** toutes les fonctionnalités **indispensables** doivent être réalisées, elles conditionnent la validation du projet. Il est attendu qu'une partie au moins des fonctionnalités **souhaitables** soit réalisée, voire leur totalité. Les fonctionnalités **optionnelles** sont peu réalisables dans ce contexte. Elles ne peuvent faire l'objet que d'une proposition, et seulement une fois les fonctionnalités souhaitables réalisées.
 
### Indispensable
 
#### I1. Lire une trace complète
- **Fonctionnalité :** l'équipe doit pouvoir visualiser chaque étape d'une trace (messages, appels d'outils, résultats, proposition finale) de manière intelligible.
- **Faisabilité :** Élevée. Les traces sont complètes.
 
#### I2. Classer les erreurs selon la taxonomie
- **Fonctionnalité :** l'équipe doit pouvoir classer automatiquement chaque trace en échec selon la taxonomie ci-dessus. Une trace peut porter plusieurs erreurs.
- **Faisabilité :** Moyenne. Les familles « Comportement agentique », « Interaction » et « Système » se détectent à partir de la trace seule. D'autres demandent l'accès à la bibliothèque ou une interprétation.
 
#### I3. Repérer les traces en échec
- **Fonctionnalité :** l'équipe doit pouvoir repérer les traces problématiques, y compris sans pouce bas : nombreux éléments proposés puis retirés, affinage long, erreur, consommation anormale.
- **Faisabilité :** Élevée. Les signaux sont dans les traces, les seuils restent à définir.
 
#### I4. Attribuer une défaillance à une étape
- **Fonctionnalité :** l'équipe doit pouvoir savoir, pour une trace en échec, quelle étape est en cause : garde-fou, recherche, tri, configuration des exercices ou rédaction.
- **Faisabilité :** Moyenne. Les étapes sont visibles dans la trace, mais l'étape responsable n'est pas toujours celle où l'erreur apparaît.

#### I5. Comparer deux lots de traces
- **Fonctionnalité :** le protocole doit permettre de comparer deux lots de traces, par exemple produits avant et après une modification du prompt système ou d'un outil, et de dire si la qualité s'améliore, se dégrade ou reste stable, catégorie par catégorie.
- **Faisabilité :** Élevée.

 
#### I6. Rendre le protocole applicable à un agent réel
- **Fonctionnalité :** le protocole doit pouvoir s'appliquer aux traces de l'agent réel sans modification. Le format de trace attendu est documenté, indépendant du jeu de données synthétiques, et un guide explique comment appliquer le protocole à un nouvel agent.
- **Faisabilité :** Élevée.
 
#### I7. Voir les problèmes récurrents
- **Fonctionnalité :** l'équipe doit pouvoir regrouper les défaillances similaires et suivre leur fréquence.
- **Faisabilité :** Moyenne.

#### I8. Expliquer un retour négatif
- **Fonctionnalité :** pour chaque pouce bas, l'équipe doit pouvoir obtenir une hypothèse de cause : la catégorie de la taxonomie, l'étape en cause et les éléments de la trace qui appuient cette hypothèse. Quand aucune cause n'est identifiable avec confiance, la trace est signalée comme incertaine au lieu de recevoir une cause par défaut.
- **Faisabilité :** Moyenne. Le pouce bas ne dit pas pourquoi : la cause doit être déduite de la trace, et certaines traces resteront ambiguës.
 
#### I9. Suivre le coût
- **Fonctionnalité :** l'équipe doit pouvoir connaître le coût moyen d'une trace, globalement et par type de demande.
- **Faisabilité :** Élevée. Les tokens se calculent à partir des messages de la trace ; une grille de prix est à fixer.
 
### Souhaitable
 
#### S1. Proposer des corrections ciblées
- **Fonctionnalité :** l'équipe doit pouvoir proposer, pour un problème récurrent, une correction du prompt système ou d'un outil, avec sa justification. Les corrections ne peuvent pas être testées sur l'agent dans le cadre du projet.
- **Faisabilité :** Moyenne.
- **Critère de validation :** un rapport présente chaque problème, son occurrence et la correction proposée, par ordre de priorité.
 
#### S2. Exploiter les éléments retirés
- **Fonctionnalité :** l'équipe doit pouvoir savoir quels contenus les praticiens retirent le plus souvent, et pour quelles situations cliniques.
- **Faisabilité :** Élevée.

#### S3. Enrichir le jeu de données synthétiques
- **Fonctionnalité :** l'équipe doit pouvoir proposer de nouveaux scénarios de traces pour les catégories d'erreurs peu ou pas couvertes, notamment celles ajoutées après la revue de littérature.
- **Faisabilité :** Moyenne.
 
#### S4. Être alerté d'une dégradation
- **Fonctionnalité :** l'équipe doit pouvoir être prévenue quand un indicateur se dégrade (taux de pouces bas, erreurs, consommation) sur un flux de traces horodatées.
- **Faisabilité :** Moyenne.
 
#### S5. Repérer les manques de la bibliothèque
- **Fonctionnalité :** l'équipe doit pouvoir identifier les demandes pour lesquelles aucun contenu adapté n'existe dans la bibliothèque.
- **Faisabilité :** Moyenne. Dépend de l'accès à la bibliothèque.

### Optionnel
 
Les erreurs cliniques sont les plus graves, mais aussi les plus difficiles à détecter. Pour juger si un exercice est contre-indiqué, prématuré ou hors sujet, il faut des connaissances en rééducation que les étudiants n'ont pas : pathologies, phases de cicatrisation, contre-indications.
 
#### O1. Détecter les erreurs de sécurité clinique
- **Fonctionnalité :** l'équipe doit pouvoir repérer automatiquement les prescriptions qui présentent un risque pour le patient :
  - contre-indication non respectée : exercice en charge malgré une consigne de décharge ;
  - exercice prématuré pour la phase thérapeutique : course juste après une opération.
- **Faisabilité :** Faible. La détection demande une expertise clinique et des informations souvent absentes de la demande. Conditionnée au Projet 3.
 
#### O2. Détecter les erreurs de pertinence clinique
- **Fonctionnalité :** l'équipe doit pouvoir repérer automatiquement les prescriptions qui ne répondent pas au besoin clinique :
  - région ou pathologie hors sujet : exercices d'épaule pour une entorse de cheville ;
  - objectif ignoré : reprise de la course demandée, aucun travail vers la course.
- **Faisabilité :** Faible. Inclure une autre zone peut relever d'un raisonnement clinique valide : la détection ne peut pas reposer sur une simple différence de zone anatomique et demande une expertise clinique. Conditionnée au Projet 3.
 
#### O3. Concevoir le rejeu d'une trace
- **Fonctionnalité :** l'équipe doit pouvoir spécifier comment, une fois le protocole appliqué à un agent réel, une trace pourrait être reprise à une étape donnée, modifiée, puis régénérée pour tester une correction. Il s'agit d'une conception, pas d'une réalisation : le projet n'a pas accès à l'agent.
- **Faisabilité :** Faible. Nécessite l'accès direct à l'agent.
 
## 5. Les exigences et contraintes
 
| Domaine | Exigence | Raison |
| --- | --- | --- |
| Données et confidentialité | Uniquement le jeu de données synthétiques de traces, aucune donnée patient réelle, aucune interaction avec l'agent | Les données de santé sont des données sensibles au sens du RGPD ; éviter toute fuite de données ou de l'agent |
| Évaluation | La vérité terrain (erreurs injectées) reste masquée pendant l'évaluation finale | Garantir que les résultats mesurent le protocole, pas la connaissance des étiquettes |
| Facilité d'usage | Utilisable par un administrateur technique ou non technique, sans formation préalable | Les problèmes doivent pouvoir être repérés et compris par l'équipe métier (commerciaux, CSM) et les développeurs, pas seulement par les data scientists |
| Environnement imposé | Tout modèle utilisé est hébergé chez OVH | Cohérence avec l'agent en production et hébergement des données en Europe |
| Budget | 60€ par clé API OVH - 1 groupe = 1 clé | Suivi de budget périodique et explicitement indiqué aux élèves de minimiser la consommation de tokens |