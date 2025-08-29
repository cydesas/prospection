import os
import json
import glob
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class KPIEvolutionProcessor:
    def __init__(self):
        """Initialise le processeur KPI Évolution"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.target_db_id = os.getenv('KPI_EVOLUTION_DB_ID')
        if not self.target_db_id:
            raise ValueError("KPI_EVOLUTION_DB_ID n'est pas défini dans les variables d'environnement")
    
    def process_data(self, raw_data: Dict[str, Any], target_db_id: str = None) -> Dict[str, Any]:
        """
        Traite les données brutes et calcule les KPIs d'évolution
        
        Args:
            raw_data: Données brutes récupérées de la base de prospection
            target_db_id: ID de la base de destination (optionnel, utilise la variable d'environnement par défaut)
        
        Returns:
            Dict contenant les résultats du traitement
        """
        if target_db_id:
            self.target_db_id = target_db_id
        
        print(f"🔄 Traitement des données pour KPI Évolution")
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
        """Calcule tous les KPIs d'évolution à partir des pages de prospection"""
        today = date.today()
        # Période de référence : 30 derniers jours
        start_date = today - timedelta(days=30)
        kpis = []
        
        # Statistiques de base
        total_leads = len(pages)
        leads_ajoutes_periode = 0
        leads_gagnes_periode = 0
        leads_perdus_periode = 0
        leads_en_nurturing = 0
        leads_nurturing_termine = 0
        leads_actifs_periode = 0
        
        # Compteurs pour les sources et responsables
        sources_stats = {}
        responsables_stats = {}
        
        for page in pages:
            properties = page.get('properties', {})
            
            # KPI 1: Leads ajoutés sur la période (Date ajout)
            date_ajout = self._get_property_value(properties, 'Date ajout')
            if date_ajout and self._is_date_in_period(date_ajout, start_date, today):
                leads_ajoutes_periode += 1
            
            # KPI 2: Leads gagnés sur la période (Statut = Gagné + Date dernière interaction)
            statut = self._get_property_value(properties, 'Statut')
            date_derniere_interaction = self._get_property_value(properties, 'Date dernière interaction')
            if (statut == 'Gagné' and 
                date_derniere_interaction and 
                self._is_date_in_period(date_derniere_interaction, start_date, today)):
                leads_gagnes_periode += 1
            
            # KPI 3: Leads perdus sur la période (Statut = Perdu + Date dernière interaction)
            if (statut == 'Perdu' and 
                date_derniere_interaction and 
                self._is_date_in_period(date_derniere_interaction, start_date, today)):
                leads_perdus_periode += 1
            
            # KPI 4: Progression nurturing (% de leads ayant terminé la séquence / total leads en nurturing)
            sequence_nurturing = self._get_property_value(properties, 'Séquence nurturing')
            etape_nurturing = self._get_property_value(properties, 'Etape nurturing')
            if sequence_nurturing:
                leads_en_nurturing += 1
                # Considérer comme terminé si l'étape est la dernière ou si le statut est gagné
                if (etape_nurturing and 'final' in etape_nurturing.lower()) or statut == 'Gagné':
                    leads_nurturing_termine += 1
            
            # KPI 5: Taux d'attrition (Leads perdus / total leads actifs) sur période
            if statut and statut not in ['Gagné', 'Perdu', 'À archiver']:
                leads_actifs_periode += 1
            
            # KPI 6: Répartition des sources (% par Source / Acquisition sur période)
            source = self._get_property_value(properties, 'Source')
            if source:
                if source not in sources_stats:
                    sources_stats[source] = 0
                sources_stats[source] += 1
            
            # KPI 7: Performance par responsable (KPI calculés par Responsable)
            responsable = self._get_property_value(properties, 'Responsable')
            if responsable:
                if responsable not in responsables_stats:
                    responsables_stats[responsable] = {
                        'total_leads': 0,
                        'leads_gagnes': 0,
                        'leads_perdus': 0,
                        'leads_en_cours': 0
                    }
                responsables_stats[responsable]['total_leads'] += 1
                
                if statut == 'Gagné':
                    responsables_stats[responsable]['leads_gagnes'] += 1
                elif statut == 'Perdu':
                    responsables_stats[responsable]['leads_perdus'] += 1
                elif statut and statut not in ['Gagné', 'Perdu', 'À archiver']:
                    responsables_stats[responsable]['leads_en_cours'] += 1
        
        # Calculer les taux
        progression_nurturing = (leads_nurturing_termine / leads_en_nurturing * 100) if leads_en_nurturing > 0 else 0
        taux_attrition = (leads_perdus_periode / leads_actifs_periode * 100) if leads_actifs_periode > 0 else 0
        
        # Créer les entrées KPI
        kpis.extend([
            self._create_kpi_entry("Leads ajoutés sur la période", leads_ajoutes_periode, f"Filtre Date ajout sur {start_date.strftime('%d/%m/%Y')} - {today.strftime('%d/%m/%Y')}"),
            self._create_kpi_entry("Leads gagnés sur la période", leads_gagnes_periode, f"Filtre Statut = Gagné + Date dernière interaction sur {start_date.strftime('%d/%m/%Y')} - {today.strftime('%d/%m/%Y')}"),
            self._create_kpi_entry("Leads perdus sur la période", leads_perdus_periode, f"Filtre Statut = Perdu + Date dernière interaction sur {start_date.strftime('%d/%m/%Y')} - {today.strftime('%d/%m/%Y')}"),
            self._create_kpi_entry("Progression nurturing", f"{progression_nurturing:.1f}%", f"({leads_nurturing_termine}/{leads_en_nurturing}) × 100"),
            self._create_kpi_entry("Taux d'attrition", f"{taux_attrition:.1f}%", f"({leads_perdus_periode}/{leads_actifs_periode}) × 100 sur période")
        ])
        
        # Créer un résumé des sources pour l'affichage
        sources_summary = []
        for source, count in sources_stats.items():
            pourcentage = (count / total_leads * 100) if total_leads > 0 else 0
            sources_summary.append(f"{source}: {pourcentage:.1f}%")
        
        if sources_summary:
            sources_text = " | ".join(sources_summary)
        else:
            sources_text = "Aucune source identifiée"
        
        kpis.append(self._create_kpi_entry(
            "Répartition des sources",
            sources_text,
            f"% par Source / Acquisition sur {start_date.strftime('%d/%m/%Y')} - {today.strftime('%d/%m/%Y')}"
        ))
        
        # Créer un résumé des performances par responsable
        responsables_summary = []
        for responsable, stats in responsables_stats.items():
            taux_gain = (stats['leads_gagnes'] / stats['total_leads'] * 100) if stats['total_leads'] > 0 else 0
            responsables_summary.append(f"{responsable}: {taux_gain:.1f}% gain ({stats['leads_gagnes']}/{stats['total_leads']})")
        
        if responsables_summary:
            responsables_text = " | ".join(responsables_summary)
        else:
            responsables_text = "Aucun responsable identifié"
        
        kpis.append(self._create_kpi_entry(
            "Performance par responsable",
            responsables_text,
            "KPI calculés par Responsable"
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
                'Leads ajoutés sur la période': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads ajoutés sur la période', '0'))
                            }
                        }
                    ]
                },
                'Leads gagnés sur la période': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads gagnés sur la période', '0'))
                            }
                        }
                    ]
                },
                'Leads perdus sur la période': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Leads perdus sur la période', '0'))
                            }
                        }
                    ]
                },
                'Progression nurturing': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Progression nurturing', '0%'))
                            }
                        }
                    ]
                },
                'Taux attrition': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Taux d\'attrition', '0%'))
                            }
                        }
                    ]
                },
                'Répartition des sources': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Répartition des sources', 'Aucune source'))
                            }
                        }
                    ]
                },
                'Performance par responsable': {
                    'rich_text': [
                        {
                            'text': {
                                'content': str(kpi_values.get('Performance par responsable', 'Aucun responsable'))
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
                print(f"  ✅ Entrée KPI Évolution insérée avec succès")
                print(f"  📊 Date: {datetime.now().strftime('%d/%m/%Y')}")
                print(f"  📈 Leads ajoutés: {kpi_values.get('Leads ajoutés sur la période', '0')}")
                print(f"  🎯 Leads gagnés: {kpi_values.get('Leads gagnés sur la période', '0')}")
                print(f"  📉 Leads perdus: {kpi_values.get('Leads perdus sur la période', '0')}")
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
    processor = KPIEvolutionProcessor()
    return processor.process_data(raw_data, target_db_id)

if __name__ == "__main__":
    # Test du module
    print("🧪 Test du module KPI Évolution")
    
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
