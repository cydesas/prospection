import os
import json
import glob
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPIOperationnelProcessor:
    def __init__(self):
        """Initialise le processeur KPI Opérationnel"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_OPERATIONNEL_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_OPERATIONNEL_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs opérationnels immédiats
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Opérationnel")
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
        """Calcule tous les KPIs opérationnels à partir des pages de prospection"""
        today = date.today()
        # Période de référence : 7 derniers jours
        start_date = today - timedelta(days=7)
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        leads_actifs = 0
        leads_sans_action_planifiee = 0
        volume_interactions_7j = 0
        total_interactions = 0
        leads_chauds = 0
        
        # Compteurs pour les statuts et interactions
        statuts_stats = {}
        interactions_temps = []
        
        for page in pages:
            properties = page.get('properties', {})
            
            # Identifier les leads actifs (Statut ≠ Gagné/Perdu/À archiver)
            statut = self._get_property_value(properties, 'Statut')
            is_actif = statut and statut not in ['Gagné', 'Perdu', 'À archiver']
            
            if is_actif:
                leads_actifs += 1
                
                # KPI 1: % de pipeline sans action planifiée
                prochaine_action = self._get_property_value(properties, 'Prochaine action')
                if not prochaine_action or prochaine_action.strip() == '':
                    leads_sans_action_planifiee += 1
                
                # KPI 2: Volume d'interactions sur 7 jours
                nb_interactions = self._get_property_value(properties, 'Nb interactions')
                if nb_interactions:
                    total_interactions += int(nb_interactions)
                
                # KPI 3: Leads chauds (Statut = En négociation/En cours + Dernière interaction < 7j)
                date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
                if (statut in ['En négociation', 'En cours'] and 
                    date_derniere_interaction and 
                    self._is_date_in_period(date_derniere_interaction, start_date, today)):
                    leads_chauds += 1
                
                # KPI 4: Temps moyen entre interactions
                date_precedente_interaction = self._get_property_value(properties, 'Date précédente interaction')
                if date_derniere_interaction and date_precedente_interaction:
                    try:
                        derniere = datetime.fromisoformat(date_derniere_interaction.replace('Z', '+00:00')).date()
                        precedente = datetime.fromisoformat(date_precedente_interaction.replace('Z', '+00:00')).date()
                        delta = (derniere - precedente).days
                        if delta >= 0:  # Éviter les dates négatives
                            interactions_temps.append(delta)
                    except:
                        pass
            
            # KPI 5: Pipeline actif par statut (Distribution instantanée par Statut)
            if statut:
                if statut not in statuts_stats:
                    statuts_stats[statut] = 0
                statuts_stats[statut] += 1
            
            # Calculer le volume d'interactions sur 7 jours
            date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
            if date_derniere_interaction and self._is_date_in_period(date_derniere_interaction, start_date, today):
                nb_interactions = self._get_property_value(properties, 'Nb interactions')
                if nb_interactions:
                    volume_interactions_7j += int(nb_interactions)
        
        # Calculer les taux et moyennes
        taux_sans_action = (leads_sans_action_planifiee / leads_actifs * 100) if leads_actifs > 0 else 0
        moyenne_interactions_par_lead = (total_interactions / leads_actifs) if leads_actifs > 0 else 0
        temps_moyen_entre_interactions = (sum(interactions_temps) / len(interactions_temps)) if interactions_temps else 0
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Taux de pipeline sans action planifiée", f"{taux_sans_action:.1f}%", f"({leads_sans_action_planifiee}/{leads_actifs}) × 100"),
            self._create_kpi_entry("Volume interactions sur 7 jours", volume_interactions_7j, f"Somme Nb interactions filtré sur dernière semaine"),
            self._create_kpi_entry("Moyenne interactions par lead actif", f"{moyenne_interactions_par_lead:.1f}", f"({total_interactions}) ÷ ({leads_actifs})"),
            self._create_kpi_entry("Temps moyen entre interactions", f"{temps_moyen_entre_interactions:.1f} jours", f"Date dernière interaction – Date précédente interaction"),
            self._create_kpi_entry("Leads chauds", leads_chauds, f"Statut = En négociation/En cours + Dernière interaction < 7j")
        ])
        
        # Créer un résumé de la distribution par statut
        if statuts_stats:
            statuts_summary = []
            for statut, count in statuts_stats.items():
                pourcentage = (count / total_leads * 100) if total_leads > 0 else 0
                statuts_summary.append(f"{statut}: {pourcentage:.1f}% ({count})")
            statuts_text = " | ".join(statuts_summary)
        else:
            statuts_text = "Aucun statut identifié"
        
        kpis.append(self._create_kpi_entry(
            "Pipeline actif par statut",
            statuts_text,
            "Distribution instantanée par Statut"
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
                'Taux de pipeline sans action planifiée': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de pipeline sans action planifiée', '0%'))
                            }
                        }
                    ]
                },
                'Volume interactions sur 7 jours': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Volume interactions sur 7 jours', '0'))
                            }
                        }
                    ]
                },
                'Moyenne interactions par lead actif': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Moyenne interactions par lead actif', '0.0'))
                            }
                        }
                    ]
                },
                'Temps moyen entre interactions': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Temps moyen entre interactions', '0 jours'))
                            }
                        }
                    ]
                },
                'Pipeline actif par statut': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Pipeline actif par statut', 'Aucun statut'))
                            }
                        }
                    ]
                },
                'Leads chauds': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads chauds', '0'))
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
                print(f"  ✅ Entrée KPI Opérationnel insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  ⚠️  Pipeline sans action: {kpi_values.get('Taux de pipeline sans action planifiée', '0%')}")
                print(f"  🔥 Leads chauds: {kpi_values.get('Leads chauds', '0')}")
                print(f"  📈 Interactions 7j: {kpi_values.get('Volume interactions sur 7 jours', '0')}")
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
    processor = KPIOperationnelProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Opérationnel")
    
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


