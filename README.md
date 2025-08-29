# Orchestrateur KPI

Cet orchestrateur exécute tous les scripts KPI avec une gestion d'erreurs complète, un système de journalisation et une fonctionnalité de nouvelle tentative.

## Fonctionnalités

- **Exécution Automatique** : Exécute tous les scripts KPI en séquence
- **Gestion d'Erreurs** : Capture et rapport d'erreurs complet
- **Logique de Nouvelle Tentative** : Relance automatiquement les scripts échoués une fois
- **Journalisation Détaillée** : Journalisation console et fichier avec horodatage
- **Protection Contre les Timeouts** : Timeout de 5 minutes par script pour éviter les blocages
- **Rapport de Résumé** : Résumé détaillé de l'exécution à la fin

## Fichiers

- `main_kpi_orchestrator.py` - Script principal de l'orchestrateur
- `run_kpis.bat` - Fichier batch Windows pour une exécution facile
- `logs/` - Répertoire contenant les journaux d'exécution

## Scripts KPI Exécutés

1. **KPI Contact** (`kpi_contact.py`)
2. **KPI Leads FR** (`kpi_leads_fr.py`)
3. **KPI Opportunité Cyde** (`kpi_opportunite_cyde.py`)
4. **KPI Opportunité FR** (`kpi_opportunite_fr.py`)

## Utilisation

### Méthode 1 : Exécution Python Directe

```bash
python main_kpi_orchestrator.py
```

### Méthode 2 : Fichier Batch Windows (Recommandé)

Double-cliquez sur `run_kpis.bat` ou exécutez-le depuis l'invite de commande :

```cmd
run_kpis.bat
```

## Journalisation

L'orchestrateur crée des journaux détaillés dans le répertoire `logs/` :

- Les fichiers de journal sont nommés avec un horodatage : `kpi_execution_AAAAMMJJ_HHMMSS.log`
- Fournit à la fois une sortie console et une journalisation fichier
- Les journaux incluent le statut d'exécution, les erreurs et les tentatives de nouvelle tentative

## Gestion d'Erreurs

- **Script Introuvable** : Enregistre l'erreur et continue avec les autres scripts
- **Timeout d'Exécution** : Timeout de 5 minutes par script
- **Erreurs d'Exécution** : Capture et enregistre toutes les exceptions
- **Logique de Nouvelle Tentative** : Relance automatiquement les scripts échoués une fois après 10 secondes
- **Dégradation Gracieuse** : Continue l'exécution même si certains scripts échouent

## Codes de Sortie

- `0` : Tous les scripts exécutés avec succès
- `1` : Un ou plusieurs scripts ont échoué

## Exemple de Sortie

```
🎯 Démarrage de l'Orchestrateur KPI
📝 Fichier de journal : logs/kpi_execution_20241201_143022.log
📋 Traitement KPI Contact (kpi_contact.py)
🚀 Démarrage de l'exécution de KPI Contact
✅ KPI Contact exécuté avec succès
✅ KPI Contact terminé
📋 Traitement KPI Leads FR (kpi_leads_fr.py)
🚀 Démarrage de l'exécution de KPI Leads FR
✅ KPI Leads FR exécuté avec succès
✅ KPI Leads FR terminé
...

==================================================
📊 RÉSUMÉ DE L'EXÉCUTION
==================================================
Total des scripts : 4
Réussis : 4
Échoués : 0

✅ Exécutés avec succès :
  - KPI Contact
  - KPI Leads FR
  - KPI Opportunité Cyde
  - KPI Opportunité FR

🎉 Tous les scripts KPI exécutés avec succès !
```

## Prérequis

- Python 3.7+
- Toutes les dépendances requises installées dans l'environnement virtuel
- Variables d'environnement correctement configurées (NOTION_API_KEY, etc.)
- Tous les fichiers de scripts KPI présents dans le même répertoire

## Dépannage

1. **Script introuvable** : Assurez-vous que tous les fichiers de scripts KPI sont dans le même répertoire
2. **Erreurs d'environnement** : Vérifiez que l'environnement virtuel est activé et que les dépendances sont installées
3. **Erreurs d'API** : Vérifiez que NOTION_API_KEY et les IDs de base de données sont correctement configurés
4. **Erreurs de timeout** : Vérifiez la connectivité réseau et le statut de l'API Notion
5. **Erreurs de permissions** : Assurez-vous d'avoir les permissions d'écriture pour la création du répertoire de journaux
