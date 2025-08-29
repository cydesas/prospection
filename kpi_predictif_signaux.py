import os
import json
import glob
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPIPredictifSignauxProcessor:
    def __init__(self):
        """Initialise le processeur KPI Prédictif Signaux"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_PREDICTIF_SIGNAUX_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_PREDICTIF_SIGNAUX_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs prédictifs signaux
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Prédictif Signaux")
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
        """Calcule tous les KPIs prédictifs signaux à partir des pages de prospection"""
        today = date.today()
        # Période de référence : 3 derniers mois pour la tendance
        start_date_3m = today - timedelta(days=90)
        # Période de référence : 30 derniers jours pour le nurturing
        start_date_30d = today - timedelta(days=30)
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        leads_nurturing = 0
        leads_nurturing_gagnes = 0
        
        # Compteurs pour les tendances sur 3 mois
        leads_ajoutes_3m = 0
        leads_gagnes_3m = 0
        
        # Compteurs mensuels pour la tendance
        monthly_stats = {
            'ajouts': {},
            'gagnes': {}
        }
        
        for page in pages:
            properties = page.get('properties', {})
            
            # KPI 1: Taux de nurturing converti
            # Identifier les leads en nurturing (avec Séquence nurturing)
            sequence_nurturing = self._get_property_value(properties, 'Séquence nurturing')
            if sequence_nurturing and sequence_nurturing.strip() != '':
                leads_nurturing += 1
                
                # Vérifier si le lead a été gagné
                statut = self._get_property_value(properties, 'Statut')
                if statut == 'Gagné':
                    leads_nurturing_gagnes += 1
            
            # KPI 2: Tendance de création vs. conversion sur 3 mois
            date_ajout = self._get_property_value(properties, 'Date ajout')
            if date_ajout and self._is_date_in_period(date_ajout, start_date_3m, today):
                leads_ajoutes_3m += 1
                
                # Extraire le mois pour les statistiques mensuelles
                try:
                    parsed_date = datetime.fromisoformat(date_ajout.replace('Z', '+00:00')).date()
                    month_key = f"{parsed_date.year}-{parsed_date.month:02d}"
                    if month_key not in monthly_stats['ajouts']:
                        monthly_stats['ajouts'][month_key] = 0
                    monthly_stats['ajouts'][month_key] += 1
                except:
                    pass
            
            # Vérifier les leads gagnés sur 3 mois
            date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
            statut = self._get_property_value(properties, 'Statut')
            if (statut == 'Gagné' and 
                date_derniere_interaction and 
                self._is_date_in_period(date_derniere_interaction, start_date_3m, today)):
                leads_gagnes_3m += 1
                
                # Extraire le mois pour les statistiques mensuelles
                try:
                    parsed_date = datetime.fromisoformat(date_derniere_interaction.replace('Z', '+00:00')).date()
                    month_key = f"{parsed_date.year}-{parsed_date.month:02d}"
                    if month_key not in monthly_stats['gagnes']:
                        monthly_stats['gagnes'][month_key] = 0
                    monthly_stats['gagnes'][month_key] += 1
                except:
                    pass
        
        # Calculer le taux de nurturing converti
        taux_nurturing_converti = (leads_nurturing_gagnes / leads_nurturing * 100) if leads_nurturing > 0 else 0
        
        # Créer la tendance de création vs. conversion
        if monthly_stats['ajouts'] and monthly_stats['gagnes']:
            # Trier les mois chronologiquement
            all_months = sorted(set(list(monthly_stats['ajouts'].keys()) + list(monthly_stats['gagnes'].keys())))
            
            tendance_data = []
            for month in all_months:
                ajouts = monthly_stats['ajouts'].get(month, 0)
                gagnes = monthly_stats['gagnes'].get(month, 0)
                ratio = (gagnes / ajouts * 100) if ajouts > 0 else 0
                
                # Formater le mois pour l'affichage
                try:
                    year, month_num = month.split('-')
                    month_name = datetime(int(year), int(month_num), 1).strftime('%b %Y')
                    tendance_data.append(f"{month_name}: {ajouts} ajouts, {gagnes} gagnés ({ratio:.1f}%)")
                except:
                    tendance_data.append(f"{month}: {ajouts} ajouts, {gagnes} gagnés ({ratio:.1f}%)")
            
            tendance_text = " | ".join(tendance_data)
        else:
            tendance_text = "Données insuffisantes pour calculer la tendance"
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Taux de nurturing converti", f"{taux_nurturing_converti:.1f}%", f"({leads_nurturing_gagnes}/{leads_nurturing}) × 100"),
            self._create_kpi_entry("Tendance de création vs. conversion", tendance_text, f"Graph leads ajoutés vs. leads gagnés sur 3 mois")
        ])
        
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
                'Taux de nurturing converti': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de nurturing converti', '0%'))
                            }
                        }
                    ]
                },
                'Tendance de création vs. conversion': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Tendance de création vs. conversion', 'Données insuffisantes'))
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
                print(f"  ✅ Entrée KPI Prédictif Signaux insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  🌱 Nurturing converti: {kpi_values.get('Taux de nurturing converti', '0%')}")
                print(f"  📈 Tendance création vs. conversion: {len(kpi_values.get('Tendance de création vs. conversion', '').split(' | '))} mois analysés")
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
    processor = KPIPredictifSignauxProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Prédictif Signaux")
    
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


