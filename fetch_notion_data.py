import os
import json
import datetime
from typing import Dict, List, Any
from notion_client import Client
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

class NotionDataFetcher:
    def __init__(self):
        """Initialise le client Notion avec le token d'authentification"""
        self.notion_token = os.getenv('NOTION_TOKEN')
        if not self.notion_token:
            raise ValueError("NOTION_TOKEN n'est pas défini dans les variables d'environnement")
        
        self.client = Client(auth=self.notion_token)
        self.database_id = os.getenv('PROSPECTION_DB_ID')
        if not self.database_id:
            raise ValueError("PROSPECTION_DB_ID n'est pas défini dans les variables d'environnement")
    
    def fetch_database_schema(self) -> Dict[str, Any]:
        """Récupère le schéma de la base de données (propriétés)"""
        try:
            database = self.client.databases.retrieve(database_id=self.database_id)
            return {
                'id': database['id'],
                'title': database['title'][0]['plain_text'] if database['title'] else 'Sans titre',
                'properties': database['properties'],
                'created_time': database['created_time'],
                'last_edited_time': database['last_edited_time']
            }
        except Exception as e:
            print(f"Erreur lors de la récupération du schéma de la base: {e}")
            return {}
    
    def fetch_all_pages(self, max_pages: int = None) -> List[Dict[str, Any]]:
        """Récupère toutes les pages de la base de données"""
        all_pages = []
        has_more = True
        start_cursor = None
        
        try:
            while has_more:
                query_params = {
                    'database_id': self.database_id,
                    'page_size': 100,  # Maximum autorisé par Notion
                }
                
                if start_cursor:
                    query_params['start_cursor'] = start_cursor
                
                response = self.client.databases.query(**query_params)
                
                # Traiter les pages récupérées
                for page in response['results']:
                    page_data = self._extract_page_data(page)
                    all_pages.append(page_data)
                    
                    # Vérifier la limite de pages si spécifiée
                    if max_pages and len(all_pages) >= max_pages:
                        has_more = False
                        break
                
                # Vérifier s'il y a plus de pages
                has_more = response['has_more']
                if has_more:
                    start_cursor = response['next_cursor']
                    
        except Exception as e:
            print(f"Erreur lors de la récupération des pages: {e}")
        
        return all_pages
    
    def _extract_page_data(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """Extrait les données d'une page Notion"""
        page_data = {
            'id': page['id'],
            'created_time': page['created_time'],
            'last_edited_time': page['last_edited_time'],
            'url': page['url'],
            'properties': {}
        }
        
        # Extraire les propriétés de la page
        for prop_name, prop_value in page['properties'].items():
            page_data['properties'][prop_name] = self._extract_property_value(prop_value)
        
        return page_data
    
    def _extract_property_value(self, prop_value: Dict[str, Any]) -> Any:
        """Extrait la valeur d'une propriété Notion selon son type"""
        prop_type = prop_value.get('type')
        
        if prop_type == 'title':
            return prop_value['title'][0]['plain_text'] if prop_value['title'] else ''
        elif prop_type == 'rich_text':
            return prop_value['rich_text'][0]['plain_text'] if prop_value['rich_text'] else ''
        elif prop_type == 'number':
            return prop_value['number']
        elif prop_type == 'select':
            return prop_value['select']['name'] if prop_value['select'] else None
        elif prop_type == 'multi_select':
            return [item['name'] for item in prop_value['multi_select']]
        elif prop_type == 'date':
            return prop_value['date']
        elif prop_type == 'checkbox':
            return prop_value['checkbox']
        elif prop_type == 'url':
            return prop_value['url']
        elif prop_type == 'email':
            return prop_value['email']
        elif prop_type == 'phone_number':
            return prop_value['phone_number']
        elif prop_type == 'formula':
            return prop_value['formula']
        elif prop_type == 'rollup':
            return prop_value['rollup']
        elif prop_type == 'people':
            return [person['name'] for person in prop_value['people']] if prop_value['people'] else []
        elif prop_type == 'files':
            return [file['name'] for file in prop_value['files']] if prop_value['files'] else []
        elif prop_type == 'relation':
            return prop_value['relation']
        else:
            return prop_value
    
    def fetch_complete_database(self) -> Dict[str, Any]:
        """Récupère la base complète avec son schéma et toutes ses pages"""
        print(f"Récupération de la base de données: {self.database_id}")
        
        # Récupérer le schéma
        schema = self.fetch_database_schema()
        print(f"Schéma récupéré: {schema.get('title', 'N/A')}")
        
        # Récupérer toutes les pages
        pages = self.fetch_all_pages()
        print(f"Nombre de pages récupérées: {len(pages)}")
        
        return {
            'schema': schema,
            'pages': pages,
            'total_pages': len(pages),
            'fetch_timestamp': str(datetime.datetime.now())
        }
    
    def save_to_json(self, data: Dict[str, Any], filename: str = None) -> str:
        """Sauvegarde les données récupérées dans un fichier JSON"""
        if filename is None:
            filename = f"notion_data_{self.database_id}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Supprimer l'ancien fichier JSON s'il existe
        import glob
        old_files = glob.glob("notion_data_*.json")
        if old_files:
            for old_file in old_files:
                try:
                    os.remove(old_file)
                    print(f"🗑️  Ancien fichier supprimé: {old_file}")
                except Exception as e:
                    print(f"⚠️  Impossible de supprimer {old_file}: {e}")
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            print(f"Données sauvegardées dans: {filename}")
            return filename
        except Exception as e:
            print(f"Erreur lors de la sauvegarde: {e}")
            return ""

def main():
    """Fonction principale pour tester le récupérateur de données"""
    try:
        # Créer l'instance du récupérateur
        fetcher = NotionDataFetcher()
        
        # Récupérer toutes les données
        complete_data = fetcher.fetch_complete_database()
        
        # Sauvegarder dans un fichier JSON
        filename = fetcher.save_to_json(complete_data)
        
        if filename:
            print(f"\n✅ Récupération terminée avec succès!")
            print(f"📊 Total des pages: {complete_data['total_pages']}")
            print(f"💾 Fichier sauvegardé: {filename}")
        else:
            print("❌ Erreur lors de la sauvegarde des données")
            
    except Exception as e:
        print(f"❌ Erreur: {e}")

if __name__ == "__main__":
    main()
