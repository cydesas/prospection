# Système de Traitement des Données Notion - KPI

Ce système permet de récupérer des données depuis une base Notion source et de les traiter pour les insérer dans 6 bases de données KPI différentes.

## 🏗️ Architecture

Le système est composé de 8 fichiers :

1. **`fetch_notion_data.py`** - Récupération des données depuis la base source
2. **`main.py`** - Orchestrateur principal du processus
3. **`kpi_situation_actuelle.py`** - Traitement pour la base KPI Situation Actuelle
4. **`kpi_evolution.py`** - Traitement pour la base KPI Évolution
5. **`kpi_predictif_pivot.py`** - Traitement pour la base KPI Prédictif Pivot
6. **`kpi_operationnel.py`** - Traitement pour la base KPI Opérationnel
7. **`kpi_predictif_signaux.py`** - Traitement pour la base KPI Prédictif Signaux
8. **`kpi_strategique.py`** - Traitement pour la base KPI Stratégique

## 🚀 Installation et Configuration

### 1. Prérequis

- Python 3.8+
- Accès aux bases de données Notion
- Token d'intégration Notion

### 2. Installation des dépendances

```bash
pip install -r requirements.txt
```

### 3. Configuration des variables d'environnement

Créer un fichier `.env` à la racine du projet avec le contenu suivant :

```bash
# Copier le contenu de env_example.txt et remplacer les valeurs
NOTION_TOKEN=your_actual_token
PROSPECTION_DB_ID=your_actual_database_id
KPI_SITUATION_ACTUELLE_DB_ID=your_actual_kpi_db_id
# ... etc pour tous les KPI
```

### 4. Obtenir les IDs des bases de données

1. Ouvrir chaque base de données dans Notion
2. L'URL sera de la forme : `https://www.notion.so/workspace/DATABASE_ID?v=...`
3. Copier le `DATABASE_ID` (32 caractères alphanumériques)

### 5. Créer une intégration Notion

1. Aller sur [https://www.notion.so/my-integrations](https://www.notion.so/my-integrations)
2. Créer une nouvelle intégration
3. Copier le token généré
4. Partager chaque base de données avec l'intégration créée

## 📖 Utilisation

### Récupération des données uniquement

```bash
python fetch_notion_data.py
```

### Exécution complète du processus

```bash
python main.py
```

## 🔧 Fonctionnalités

### Fichier `fetch_notion_data.py`

- **Récupération complète** : Récupère toutes les pages et propriétés de la base source
- **Gestion de la pagination** : Gère automatiquement les bases avec plus de 100 pages
- **Extraction intelligente** : Extrait correctement tous les types de propriétés Notion
- **Sauvegarde JSON** : Sauvegarde les données dans un fichier JSON timestampé

### Fichier `main.py`

- **Orchestration** : Coordonne l'ensemble du processus
- **Vérification** : Vérifie la présence de toutes les variables d'environnement
- **Gestion d'erreurs** : Gère les erreurs de manière robuste
- **Rapport** : Génère un rapport détaillé de l'exécution

## 📊 Types de données supportés

Le système supporte tous les types de propriétés Notion :

- ✅ Title (Titre)
- ✅ Rich Text (Texte riche)
- ✅ Number (Nombre)
- ✅ Select (Sélection)
- ✅ Multi-select (Sélection multiple)
- ✅ Date
- ✅ Checkbox (Case à cocher)
- ✅ URL
- ✅ Email
- ✅ Phone Number (Numéro de téléphone)
- ✅ Formula (Formule)
- ✅ Rollup (Agrégation)
- ✅ People (Personnes)
- ✅ Files (Fichiers)
- ✅ Relation

## 🚨 Gestion des erreurs

Le système gère automatiquement :

- Variables d'environnement manquantes
- Erreurs de connexion à Notion
- Erreurs d'API Notion
- Erreurs de sauvegarde des fichiers
- Timeouts et limites de taux

## 📝 Prochaines étapes

Pour compléter le système, il faut créer les 6 modules de traitement KPI :

1. **`kpi_situation_actuelle.py`** - Implémenter la fonction `process_data()`
2. **`kpi_evolution.py`** - Implémenter la fonction `process_data()`
3. **`kpi_predictif_pivot.py`** - Implémenter la fonction `process_data()`
4. **`kpi_operationnel.py`** - Implémenter la fonction `process_data()`
5. **`kpi_predictif_signaux.py`** - Implémenter la fonction `process_data()`
6. **`kpi_strategique.py`** - Implémenter la fonction `process_data()`

Chaque module doit implémenter une fonction `process_data(raw_data, target_db_id)` qui :

- Traite les données brutes récupérées
- Applique la logique métier spécifique au KPI
- Insère les données traitées dans la base de destination

## 🔍 Débogage

### Vérifier la configuration

```bash
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('NOTION_TOKEN:', '✅' if os.getenv('NOTION_TOKEN') else '❌')"
```

### Tester la connexion Notion

```bash
python -c "from fetch_notion_data import NotionDataFetcher; fetcher = NotionDataFetcher(); print('Connexion OK')"
```

## 📞 Support

En cas de problème :

1. Vérifier les variables d'environnement
2. Vérifier les permissions Notion
3. Vérifier la connectivité réseau
4. Consulter les logs d'erreur détaillés
