import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

def check_environment_variables():
    """Vérifie que toutes les variables d'environnement nécessaires sont définies"""
    required_vars = [
        'NOTION_TOKEN',
        'PROSPECTION_DB_ID',
        'KPI_SITUATION_ACTUELLE_DB_ID',
        'KPI_EVOLUTION_DB_ID',
        'KPI_PREDICTIF_PIVOT_DB_ID',
        'KPI_OPERATIONNEL_DB_ID',
        'KPI_PREDICTIF_SIGNAUX_DB_ID',
        'KPI_STRATEGIQUE_DB_ID'
    ]
    
    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print("❌ Variables d'environnement manquantes:")
        for var in missing_vars:
            print(f"   - {var}")
        print("\nVeuillez créer un fichier .env avec ces variables.")
        return False
    
    print("✅ Toutes les variables d'environnement sont configurées")
    return True

def run_fetch_phase():
    """Exécute la phase de récupération des données depuis la base source"""
    print("\n🔄 PHASE 1: Récupération des données depuis la base source")
    print("=" * 60)
    
    try:
        from fetch_notion_data import NotionDataFetcher
        
        # Créer l'instance du récupérateur
        fetcher = NotionDataFetcher()
        
        # Récupérer toutes les données
        complete_data = fetcher.fetch_complete_database()
        
        # Sauvegarder dans un fichier JSON
        filename = fetcher.save_to_json(complete_data)
        
        if filename:
            print(f"\n✅ Phase 1 terminée avec succès!")
            print(f"📊 Total des pages récupérées: {complete_data['total_pages']}")
            print(f"💾 Fichier de données: {filename}")
            return filename, complete_data
        else:
            print("❌ Erreur lors de la sauvegarde des données")
            return None, None
            
    except Exception as e:
        print(f"❌ Erreur lors de la phase de récupération: {e}")
        return None, None

def run_processing_phases(data_filename, raw_data):
    """Exécute les phases de traitement des données pour chaque base KPI"""
    print("\n🔄 PHASE 2: Traitement des données pour les bases KPI")
    print("=" * 60)
    
    # Liste des modules de traitement à créer
    processing_modules = [
        ('kpi_situation_actuelle', 'KPI_SITUATION_ACTUELLE_DB_ID'),
        ('kpi_evolution', 'KPI_EVOLUTION_DB_ID'),
        ('kpi_predictif_pivot', 'KPI_PREDICTIF_PIVOT_DB_ID'),
        ('kpi_operationnel', 'KPI_OPERATIONNEL_DB_ID'),
        ('kpi_predictif_signaux', 'KPI_PREDICTIF_SIGNAUX_DB_ID'),
        ('kpi_strategique', 'KPI_STRATEGIQUE_DB_ID')
    ]
    
    results = {}
    
    for module_name, db_env_var in processing_modules:
        print(f"\n📊 Traitement pour {module_name.replace('_', ' ').title()}")
        print("-" * 40)
        
        try:
            # Essayer d'importer le module de traitement
            module = __import__(module_name)
            
            # Appeler la fonction de traitement principale
            if hasattr(module, 'process_data'):
                result = module.process_data(raw_data, os.getenv(db_env_var))
                results[module_name] = result
                print(f"✅ {module_name} traité avec succès")
            else:
                print(f"⚠️  Module {module_name} n'a pas de fonction process_data")
                results[module_name] = None
                
        except ImportError:
            print(f"⚠️  Module {module_name} non trouvé - à créer")
            results[module_name] = None
        except Exception as e:
            print(f"❌ Erreur lors du traitement de {module_name}: {e}")
            results[module_name] = None
    
    return results

def generate_summary_report(results, start_time):
    """Génère un rapport de synthèse de l'exécution"""
    end_time = datetime.now()
    duration = end_time - start_time
    
    print("\n" + "=" * 60)
    print("📋 RAPPORT DE SYNTHÈSE")
    print("=" * 60)
    print(f"⏰ Début d'exécution: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⏰ Fin d'exécution: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"⏱️  Durée totale: {duration}")
    
    print(f"\n📊 Résultats par module:")
    for module_name, result in results.items():
        status = "✅ Succès" if result is not None else "❌ Échec"
        print(f"   - {module_name.replace('_', ' ').title()}: {status}")
    
    success_count = sum(1 for result in results.values() if result is not None)
    total_count = len(results)
    
    print(f"\n📈 Statistiques:")
    print(f"   - Modules traités avec succès: {success_count}/{total_count}")
    print(f"   - Taux de succès: {(success_count/total_count)*100:.1f}%")
    
    if success_count == total_count:
        print("\n🎉 Tous les modules ont été traités avec succès!")
    else:
        print(f"\n⚠️  {total_count - success_count} module(s) ont échoué")

def main():
    """Fonction principale orchestrant l'ensemble du processus"""
    start_time = datetime.now()
    
    print("🚀 DÉMARRAGE DU PROCESSUS DE TRAITEMENT DES DONNÉES NOTION")
    print("=" * 60)
    
    # Vérifier les variables d'environnement
    if not check_environment_variables():
        print("\n❌ Arrêt du processus - variables d'environnement manquantes")
        sys.exit(1)
    
    # Phase 1: Récupération des données
    data_filename, raw_data = run_fetch_phase()
    if not data_filename:
        print("\n❌ Arrêt du processus - échec de la récupération des données")
        sys.exit(1)
    
    # Phase 2: Traitement des données
    results = run_processing_phases(data_filename, raw_data)
    
    # Générer le rapport de synthèse
    generate_summary_report(results, start_time)
    
    print("\n🏁 Processus terminé!")

if __name__ == "__main__":
    main()
