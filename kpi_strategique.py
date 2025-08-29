import os
import json
import glob
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPIStrategiqueProcessor:
    def __init__(self):
        """Initialise le processeur KPI Stratégique"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_STRATEGIQUE_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_STRATEGIQUE_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs stratégiques
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Stratégique")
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
        """Calcule tous les KPIs stratégiques à partir des pages de prospection"""
        today = date.today()
        # Période de référence : 6 derniers mois pour l'évolution
        start_date_6m = today - timedelta(days=180)
        # Période de référence : 30 derniers jours pour les KPIs actuels
        start_date_30d = today - timedelta(days=30)
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        
        # Compteurs pour les segments
        segments_stats = {}
        
        # Compteurs pour les relances
        leads_a_relancer = 0
        relances_efficaces = 0
        
        # Compteurs pour les pertes par motif
        pertes_par_motif = {}
        pertes_evolution = {}
        
        # Compteurs pour les responsables
        responsables_stats = {}
        
        for page in pages:
            properties = page.get('properties', {})
            
            # KPI 1: Taux de conversion par segment
            segment = self._get_property_value(properties, 'Segment')
            statut = self._get_property_value(properties, 'Statut')
            
            if segment:
                if segment not in segments_stats:
                    segments_stats[segment] = {'total': 0, 'gagnes': 0}
                segments_stats[segment]['total'] += 1
                
                if statut == 'Gagné':
                    segments_stats[segment]['gagnes'] += 1
            
            # KPI 2: Taux de relance efficace
            # Identifier les leads à relancer
            if statut == 'À relancer' or self._get_property_value(properties, 'Prochaine action') == 'À relancer':
                leads_a_relancer += 1
                
                # Vérifier si le lead est passé en étape supérieure (statut amélioré)
                statut_actuel = statut
                if statut_actuel and statut_actuel not in ['À relancer', 'Perdu', 'À archiver']:
                    relances_efficaces += 1
            
            # KPI 3: Évolution des pertes par motif
            if statut == 'Perdu':
                motif_perte = self._get_property_value(properties, 'Motif perte')
                if motif_perte:
                    if motif_perte not in pertes_par_motif:
                        pertes_par_motif[motif_perte] = 0
                    pertes_par_motif[motif_perte] += 1
                    
                    # Analyser l'évolution temporelle
                    date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
                    if date_derniere_interaction and self._is_date_in_period(date_derniere_interaction, start_date_6m, today):
                        try:
                            parsed_date = datetime.fromisoformat(date_derniere_interaction.replace('Z', '+00:00')).date()
                            month_key = f"{parsed_date.year}-{parsed_date.month:02d}"
                            if month_key not in pertes_evolution:
                                pertes_evolution[month_key] = {}
                            if motif_perte not in pertes_evolution[month_key]:
                                pertes_evolution[month_key][motif_perte] = 0
                            pertes_evolution[month_key][motif_perte] += 1
                        except:
                            pass
            
            # KPI 4: Rendement par responsable
            responsable = self._get_property_value(properties, 'Responsable')
            if responsable:
                if responsable not in responsables_stats:
                    responsables_stats[responsable] = {'total': 0, 'gagnes': 0, 'traites': 0}
                responsables_stats[responsable]['total'] += 1
                
                if statut == 'Gagné':
                    responsables_stats[responsable]['gagnes'] += 1
                
                # Considérer comme "traité" si le statut a changé ou s'il y a eu une interaction récente
                date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
                if date_derniere_interaction and self._is_date_in_period(date_derniere_interaction, start_date_30d, today):
                    responsables_stats[responsable]['traites'] += 1
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Taux de relance efficace", f"{(relances_efficaces/leads_a_relancer*100):.1f}%" if leads_a_relancer > 0 else "0%", f"({relances_efficaces}/{leads_a_relancer}) × 100"),
            self._create_kpi_entry("Rendement par responsable", self._format_responsables_rendement(responsables_stats), f"(Leads gagnés ÷ Leads traités) par commercial")
        ])
        
        # Créer le taux de conversion par segment
        if segments_stats:
            segments_summary = []
            for segment, stats in segments_stats.items():
                taux_conversion = (stats['gagnes'] / stats['total'] * 100) if stats['total'] > 0 else 0
                segments_summary.append(f"{segment}: {taux_conversion:.1f}% ({stats['gagnes']}/{stats['total']})")
            segments_text = " | ".join(segments_summary)
        else:
            segments_text = "Aucun segment identifié"
        
        kpis.append(self._create_kpi_entry(
            "Taux de conversion par segment",
            segments_text,
            f"(Leads gagnés ÷ Leads dans segment)"
        ))
        
        # Créer l'évolution des pertes par motif
        if pertes_evolution:
            evolution_summary = []
            # Trier les mois chronologiquement
            sorted_months = sorted(pertes_evolution.keys())
            
            for month in sorted_months[-3:]:  # Derniers 3 mois
                try:
                    year, month_num = month.split('-')
                    month_name = datetime(int(year), int(month_num), 1).strftime('%b %Y')
                    month_data = []
                    for motif, count in pertes_evolution[month].items():
                        month_data.append(f"{motif}: {count}")
                    evolution_summary.append(f"{month_name}: {' | '.join(month_data)}")
                except:
                    evolution_summary.append(f"{month}: {' | '.join([f'{motif}: {count}' for motif, count in pertes_evolution[month].items()])}")
            
            evolution_text = " | ".join(evolution_summary)
        else:
            evolution_text = "Aucune perte analysée sur la période"
        
        kpis.append(self._create_kpi_entry(
            "Évolution des pertes par motif",
            evolution_text,
            f"Suivi du % par Motif perte dans le temps"
        ))
        
        return kpis
    
    def _format_responsables_rendement(self, responsables_stats: Dict[str, Dict[str, int]]) -> str:
        """Formate le rendement par responsable"""
        if not responsables_stats:
            return "Aucun responsable identifié"
        
        rendement_summary = []
        for responsable, stats in responsables_stats.items():
            if stats['traites'] > 0:
                rendement = (stats['gagnes'] / stats['traites'] * 100)
                rendement_summary.append(f"{responsable}: {rendement:.1f}% ({stats['gagnes']}/{stats['traites']})")
            else:
                rendement_summary.append(f"{responsable}: 0% (0/0)")
        
        return " | ".join(rendement_summary)
    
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
                'Taux de conversion par segment': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de conversion par segment', 'Aucun segment'))
                            }
                        }
                    ]
                },
                'Taux de relance efficace': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux de relance efficace', '0%'))
                            }
                        }
                    ]
                },
                'Évolution des pertes par motif': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Évolution des pertes par motif', 'Aucune perte analysée'))
                            }
                        }
                    ]
                },
                'Rendement par responsable': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Rendement par responsable', 'Aucun responsable'))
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
                print(f"  ✅ Entrée KPI Stratégique insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  🎯 Relance efficace: {kpi_values.get('Taux de relance efficace', '0%')}")
                print(f"  👥 Responsables analysés: {len(kpi_values.get('Rendement par responsable', '').split(' | '))}")
                print(f"  📈 Segments analysés: {len(kpi_values.get('Taux de conversion par segment', '').split(' | '))}")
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
    processor = KPIStrategiqueProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Stratégique")
    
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


