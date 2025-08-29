import os
import json
import glob
from datetime import datetime, date
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPISituationActuelleProcessor:
    def __init__(self):
        """Initialise le processeur KPI Situation Actuelle"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_SITUATION_ACTUELLE_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_SITUATION_ACTUELLE_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs de situation actuelle
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Situation Actuelle")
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
        """Calcule tous les KPIs à partir des pages de prospection"""
        today = date.today()
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        leads_actifs = 0
        leads_a_traiter_aujourd_hui = 0
        leads_en_retard = 0
        leads_en_negociation = 0
        leads_a_relancer = 0
        leads_avec_reponse = 0
        leads_rdv_planifie_ou_effectue = 0
        leads_gagnes = 0
        leads_perdus = 0
        
        # Compteurs pour le nurturing
        nurturing_stats = {}
        
        for page in pages:
            properties = page.get('properties', {})
            
            # KPI 1: Nombre de leads actifs (Statut ≠ Gagné/Perdu/À archiver)
            statut = self._get_property_value(properties, 'Statut')
            if statut and statut not in ['Gagné', 'Perdu', 'À archiver']:
                leads_actifs += 1
            
            # KPI 2: Leads à traiter aujourd'hui
            date_prochaine_action = self._get_property_value(properties, 'Date prochaine action')
            if date_prochaine_action and self._is_date_today(date_prochaine_action):
                leads_a_traiter_aujourd_hui += 1
            
            # KPI 3: Leads en retard
            if date_prochaine_action and self._is_date_past(date_prochaine_action):
                leads_en_retard += 1
            
            # KPI 4: Leads en négociation
            if statut and statut in ['En cours', 'Négociation', 'Évaluation']:
                leads_en_negociation += 1
            
            # KPI 5: Leads à relancer
            prochaine_action = self._get_property_value(properties, 'Prochaine action')
            if (statut == 'À relancer' or 
                (prochaine_action and 'relancer' in prochaine_action.lower())):
                leads_a_relancer += 1
            
            # KPI 6: Taux de réponse global
            reponse_obtenue = self._get_property_value(properties, 'Réponse obtenue')
            if reponse_obtenue and reponse_obtenue != 'Pas de réponse':
                leads_avec_reponse += 1
            
            # KPI 7: Taux de conversion lead → RDV
            if statut in ['RDV planifié', 'RDV effectué']:
                leads_rdv_planifie_ou_effectue += 1
            
            # KPI 8: Taux de closing
            if statut == 'Gagné':
                leads_gagnes += 1
            elif statut == 'Perdu':
                leads_perdus += 1
            
            # KPI 9: Avancement nurturing
            sequence_nurturing = self._get_property_value(properties, 'Séquence nurturing')
            etape_nurturing = self._get_property_value(properties, 'Etape nurturing')
            
            if sequence_nurturing:
                if sequence_nurturing not in nurturing_stats:
                    nurturing_stats[sequence_nurturing] = {}
                if etape_nurturing:
                    if etape_nurturing not in nurturing_stats[sequence_nurturing]:
                        nurturing_stats[sequence_nurturing][etape_nurturing] = 0
                    nurturing_stats[sequence_nurturing][etape_nurturing] += 1
        
        # Calculer les taux
        taux_reponse_global = (leads_avec_reponse / total_leads * 100) if total_leads > 0 else 0
        taux_conversion_rdv = (leads_rdv_planifie_ou_effectue / total_leads * 100) if total_leads > 0 else 0
        taux_closing = (leads_gagnes / (leads_gagnes + leads_perdus) * 100) if (leads_gagnes + leads_perdus) > 0 else 0
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Nombre de leads actifs", leads_actifs, f"Statut ≠ Gagné/Perdu/À archiver"),
            self._create_kpi_entry("Leads à traiter aujourd'hui", leads_a_traiter_aujourd_hui, f"Date prochaine action = {today.strftime('%d/%m/%Y')}"),
            self._create_kpi_entry("Leads en retard", leads_en_retard, "Date prochaine action < aujourd'hui"),
            self._create_kpi_entry("Leads en négociation", leads_en_negociation, "Statut = En cours / négociation / évaluation"),
            self._create_kpi_entry("Leads à relancer", leads_a_relancer, "Statut = À relancer OU Prochaine action = À relancer"),
            self._create_kpi_entry("Taux de réponse global", f"{taux_reponse_global:.1f}%", f"({leads_avec_reponse}/{total_leads}) × 100"),
            self._create_kpi_entry("Taux de conversion lead → RDV", f"{taux_conversion_rdv:.1f}%", f"({leads_rdv_planifie_ou_effectue}/{total_leads}) × 100"),
            self._create_kpi_entry("Taux de closing", f"{taux_closing:.1f}%", f"({leads_gagnes}/{leads_gagnes + leads_perdus}) × 100")
        ])
        
        # Créer un résumé du nurturing pour l'affichage
        nurturing_summary = []
        for sequence, etapes in nurturing_stats.items():
            for etape, count in etapes.items():
                nurturing_summary.append(f"{sequence} - {etape}: {count}")
        
        # Ajouter un KPI de nurturing consolidé
        if nurturing_summary:
            nurturing_text = " | ".join(nurturing_summary)
        else:
            nurturing_text = "Aucun nurturing en cours"
        
        kpis.append(self._create_kpi_entry(
            "Avancement nurturing",
            nurturing_text,
            "Répartition par Séquence nurturing et Etape nurturing"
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
    
    def _is_date_today(self, date_value: Any) -> bool:
        """Vérifie si une date est aujourd'hui"""
        if isinstance(date_value, str):
            try:
                parsed_date = datetime.fromisoformat(date_value.replace('Z', '+00:00')).date()
                return parsed_date == date.today()
            except:
                return False
        elif isinstance(date_value, dict) and 'start' in date_value:
            try:
                parsed_date = datetime.fromisoformat(date_value['start'].replace('Z', '+00:00')).date()
                return parsed_date == date.today()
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
                if kpi_name == "Nombre de leads actifs":
                    kpi_values['Nombre de leads actifs'] = kpi['Valeur']
                elif kpi_name == "Leads à traiter aujourd'hui":
                    kpi_values['Leads à traiter aujourd\'hui'] = kpi['Valeur']
                elif kpi_name == "Leads en retard":
                    kpi_values['Leads en retard'] = kpi['Valeur']
                elif kpi_name == "Leads en négociation":
                    kpi_values['Leads en négociation'] = kpi['Valeur']
                elif kpi_name == "Leads à relancer":
                    kpi_values['Leads à relancer'] = kpi['Valeur']
                elif kpi_name == "Taux de réponse global":
                    kpi_values['Taux de réponse global'] = kpi['Valeur']
                elif kpi_name == "Taux de conversion lead → RDV":
                    kpi_values['Taux de conversion lead → RDV'] = kpi['Valeur']
                elif kpi_name == "Taux de closing":
                    kpi_values['Taux de closing'] = kpi['Valeur']
                elif "Avancement nurturing" in kpi_name:
                    # Pour le nurturing, on va créer un résumé
                    if 'Avancement nurturing' not in kpi_values:
                        kpi_values['Avancement nurturing'] = []
                    kpi_values['Avancement nurturing'].append(f"{kpi_name}: {kpi['Valeur']}")
            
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
                'Nombre de leads actifs': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Nombre de leads actifs', '0'))
                            }
                        }
                    ]
                },
                                 'Leads à traiter': {
                     'rich_text': [
                         {
                             'text': {
                                 'content': str(kpi_values.get('Leads à traiter aujourd\'hui', '0'))
                             }
                         }
                     ]
                 },
                'Leads en retard': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads en retard', '0'))
                            }
                        }
                    ]
                },
                'Leads en négociation': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads en négociation', '0'))
                            }
                        }
                    ]
                },
                'Leads à relancer': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads à relancer', '0'))
                            }
                        }
                    ]
                },
                'Taux de réponse global': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de réponse global', '0%'))
                            }
                        }
                    ]
                },
                'Taux de conversion lead → RDV': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de conversion lead → RDV', '0%'))
                            }
                        }
                    ]
                },
                'Taux de closing': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de closing', '0%'))
                            }
                        }
                    ]
                },
                'Avancement nurturing': {
                    'rich_text': [
                        {
                            'text': {
                                'content': ' | '.join(kpi_values.get('Avancement nurturing', ['Aucun']))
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
                print(f"  ✅ Entrée KPI Situation Actuelle insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  📈 Leads actifs: {kpi_values.get('Nombre de leads actifs', '0')}")
                # Utiliser une variable pour éviter l'erreur de f-string
                leads_a_traiter = kpi_values.get('Leads à traiter aujourd\'hui', '0')
                print(f"  📅 À traiter aujourd'hui: {leads_a_traiter}")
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
    processor = KPISituationActuelleProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Situation Actuelle")
    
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
