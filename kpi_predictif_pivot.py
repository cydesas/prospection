import os
import json
import glob
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPIPredictifPivotProcessor:
    def __init__(self):
        """Initialise le processeur KPI Prédictif Pivot"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_PREDICTIF_PIVOT_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_PREDICTIF_PIVOT_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs prédictifs pivot
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Prédictif Pivot")
        print(f"📊 Analyse de {raw_data.get('total_pages', 0)} pages")
        
        try:
            # Extraire les pages et le schéma
            pages = raw_data.get('pages', [])
            schema = raw_data.get('schema', {})
            
            if not pages:
                print("❌ Aucune page trouvée dans les données")
                return None
            
            # Calculer tous les KPIs
            kpis = self._calculate_all_kpis(pages)
            
            # Insérer les KPIs dans la base de destination
            inserted_count = self._insert_kpis_to_notion(kpis)
            
            result = {
                'kpis_calculated': len(kpis),
                'kpis_inserted': inserted_count,
                'timestamp': datetime.now().isoformat(),
                'status': 'success'
            }
            
            print(f"✅ Traitement terminé: {inserted_count} KPIs insérés")
            return result
            
        except Exception as e:
            print(f"❌ Erreur lors du traitement: {e}")
            return None
    
    def _calculate_all_kpis(self, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Calcule tous les KPIs prédictifs pivot à partir des pages de prospection"""
        today = date.today()
        # Période de référence : 30 derniers jours
        start_date = today - timedelta(days=30)
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        pipeline_risque = 0
        leads_ajoutes_periode = 0
        leads_traites_periode = 0
        
        # Compteurs pour les canaux et étapes
        canaux_stats = {}
        etapes_stats = {}
        
        for page in pages:
            properties = page.get('properties', {})
            
            # KPI 1: Pipeline à risque (Leads dont Date prochaine action est dépassée + Nb interactions < 2)
            date_prochaine_action = self._get_property_value(properties, 'Date prochaine action')
            nb_interactions = self._get_property_value(properties, 'Nb interactions')
            
            if (date_prochaine_action and 
                self._is_date_past(date_prochaine_action) and 
                nb_interactions and 
                int(nb_interactions) < 2):
                pipeline_risque += 1
            
            # KPI 2: Taux de réponse par canal (Taux de réponse groupé par Source / Acquisition)
            source = self._get_property_value(properties, 'Source')
            reponse_obtenue = self._get_property_value(properties, 'Réponse obtenue')
            
            if source:
                if source not in canaux_stats:
                    canaux_stats[source] = {'total': 0, 'avec_reponse': 0}
                canaux_stats[source]['total'] += 1
                
                if reponse_obtenue and reponse_obtenue != 'Pas de réponse':
                    canaux_stats[source]['avec_reponse'] += 1
            
            # KPI 3: Concentration pipeline (% de leads dans 1 ou 2 étapes précises)
            statut = self._get_property_value(properties, 'Statut')
            if statut:
                if statut not in etapes_stats:
                    etapes_stats[statut] = 0
                etapes_stats[statut] += 1
            
            # KPI 4: Rythme d'ajout vs. traitement (Leads ajoutés / Leads traités sur période)
            date_ajout = self._get_property_value(properties, 'Date ajout')
            if date_ajout and self._is_date_in_period(date_ajout, start_date, today):
                leads_ajoutes_periode += 1
            
            # Considérer comme "traité" si le statut a changé ou s'il y a eu une interaction récente
            date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
            if date_derniere_interaction and self._is_date_in_period(date_derniere_interaction, start_date, today):
                leads_traites_periode += 1
        
        # Calculer les taux
        rythme_ajout_traitement = (leads_ajoutes_periode / leads_traites_periode) if leads_traites_periode > 0 else 0
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Pipeline à risque", pipeline_risque, "Leads dont Date prochaine action est dépassée + Nb interactions < 2"),
            self._create_kpi_entry("Rythme ajout vs. traitement", f"{rythme_ajout_traitement:.2f}", f"Leads ajoutés ({leads_ajoutes_periode}) / Leads traités ({leads_traites_periode}) sur période")
        ])
        
        # Créer un résumé des taux de réponse par canal
        canaux_summary = []
        for canal, stats in canaux_stats.items():
            taux_reponse = (stats['avec_reponse'] / stats['total'] * 100) if stats['total'] > 0 else 0
            canaux_summary.append(f"{canal}: {taux_reponse:.1f}% ({stats['avec_reponse']}/{stats['total']})")
        
        if canaux_summary:
            canaux_text = " | ".join(canaux_summary)
        else:
            canaux_text = "Aucun canal identifié"
        
        kpis.append(self._create_kpi_entry(
            "Taux de réponse par canal",
            canaux_text,
            "Taux de réponse groupé par Source / Acquisition"
        ))
        
        # Créer un résumé de la concentration pipeline
        if etapes_stats:
            # Trier par nombre de leads décroissant
            etapes_triees = sorted(etapes_stats.items(), key=lambda x: x[1], reverse=True)
            concentration_text = " | ".join([f"{etape}: {count} leads" for etape, count in etapes_triees[:3]])
        else:
            concentration_text = "Aucune étape identifiée"
        
        kpis.append(self._create_kpi_entry(
            "Concentration pipeline",
            concentration_text,
            "% de leads dans 1 ou 2 étapes précises (ex. En négociation)"
        ))
        
        return kpis
    
    def _get_property_value(self, properties: Dict[str, Any], property_name: str) -> Any:
        """Extrait la valeur d'une propriété Notion"""
        if property_name in properties:
            prop = properties[property_name]
            if isinstance(prop, dict):
                prop_type = prop.get('type')
                if prop_type == 'title' and prop.get('title'):
                    return prop['title'][0]['plain_text']
                elif prop_type == 'rich_text' and prop.get('rich_text'):
                    return prop['rich_text'][0]['plain_text']
                elif prop_type == 'select' and prop.get('select'):
                    return prop['select']['name']
                elif prop_type == 'date' and prop.get('date'):
                    return prop['date']['start']
                elif prop_type == 'number':
                    return prop.get('number')
                elif prop_type == 'checkbox':
                    return prop.get('checkbox')
                else:
                    return prop
            else:
                return prop
        return None
    
    def _is_date_in_period(self, date_value: Any, start_date: date, end_date: date) -> bool:
        """Vérifie si une date est dans la période spécifiée"""
        if isinstance(date_value, str):
            try:
                parsed_date = datetime.fromisoformat(date_value.replace('Z', '+00:00')).date()
                return start_date <= parsed_date <= end_date
            except:
                return False
        elif isinstance(date_value, dict) and 'start' in date_value:
            try:
                parsed_date = datetime.fromisoformat(date_value['start'].replace('Z', '+00:00')).date()
                return start_date <= parsed_date <= end_date
            except:
                return False
        return False
    
    def _is_date_past(self, date_value: Any) -> bool:
        """Vérifie si une date est dans le passé"""
        if isinstance(date_value, str):
            try:
                parsed_date = datetime.fromisoformat(date_value.replace('Z', '+00:00')).date()
                return parsed_date < date.today()
            except:
                return False
        elif isinstance(date_value, dict) and 'start' in date_value:
            try:
                parsed_date = datetime.fromisoformat(date_value['start'].replace('Z', '+00:00')).date()
                return parsed_date < date.today()
            except:
                return False
        return False
    
    def _create_kpi_entry(self, kpi_name: str, value: Any, description: str) -> Dict[str, Any]:
        """Crée une entrée KPI structurée pour l'insertion dans Notion"""
        return {
            'KPI': kpi_name,
            'Valeur': str(value),
            'Description': description,
            'Date de calcul': datetime.now().isoformat(),
            'Source': 'Base de prospection'
        }
    
    def _insert_kpis_to_notion(self, kpis: List[Dict[str, Any]]) -> int:
        """Insère les KPIs calculés dans la base Notion de destination"""
        try:
            # Créer une seule entrée avec tous les KPIs
            # Extraire les valeurs des KPIs principaux
            kpi_values = {}
            for kpi in kpis:
                kpi_name = kpi['KPI']
                kpi_values[kpi_name] = kpi['Valeur']
            
            # Préparer les propriétés pour l'insertion
            properties = {
                'Date/Période': {
                    'title': [
                        {
                            'text': {
                                'content': datetime.now().strftime('%d/%m/%Y')
                            }
                        }
                    ]
                },
                'Pipeline à risque': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Pipeline à risque', '0'))
                            }
                        }
                    ]
                },
                'Taux de réponse par canal': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de réponse par canal', 'Aucun canal'))
                            }
                        }
                    ]
                },
                'Concentration pipeline': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Concentration pipeline', 'Aucune étape'))
                            }
                        }
                    ]
                },
                'Rythme ajout vs. traitement': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Rythme ajout vs. traitement', '0.00'))
                            }
                        }
                    ]
                }
            }
            
            # Insérer la page dans Notion
            response = self.client.pages.create(
                parent={'database_id': self.target_db_id},
                properties=properties
            )
            
            if response and response.get('id'):
                print(f"  ✅ Entrée KPI Prédictif Pivot insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  ⚠️  Pipeline à risque: {kpi_values.get('Pipeline à risque', '0')}")
                print(f"  📈 Rythme ajout/traitement: {kpi_values.get('Rythme ajout vs. traitement', '0.00')}")
                return 1
            else:
                print(f"  ⚠️  Échec de l'insertion de l'entrée KPI")
                return 0
                
        except Exception as e:
            print(f"  ❌ Erreur lors de l'insertion: {e}")
            return 0

def process_data(raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
    """
    Fonction principale appelée par le module principal
    
    Args:
        raw_data: Données brutes récupérées de la base de prospection
        target_db_id: ID de la base de destination
    
    Returns:
        Dict contenant les résultats du traitement
    """
    processor = KPIPredictifPivotProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Prédictif Pivot")
    
    # Supprimer l'ancien fichier JSON s'il existe
    json_files = glob.glob("notion_data_*.json")
    if json_files:
        for old_file in json_files:
            try:
                os.remove(old_file)
                print(f"🗑️  Fichier supprimé: {old_file}")
            except Exception as e:
                print(f"⚠️  Impossible de supprimer {old_file}: {e}")
    
    # Charger des données de test depuis un fichier JSON si disponible
    test_file = "notion_data_*.json"
    
    json_files = glob.glob(test_file)
    if json_files:
        latest_file = max(json_files, key=os.path.getctime)
        print(f"📁 Fichier de test trouvé: {latest_file}")
        
        with open(latest_file, 'r', encoding='utf-8') as f:
            test_data = json.load(f)
        
        result = process_data(test_data)
        if result:
            print(f"✅ Test réussi: {result}")
        else:
            print("❌ Test échoué")
    else:
        print("⚠️  Aucun fichier de données trouvé pour le test")
        print("   Exécutez d'abord: python fetch_notion_data.py")


