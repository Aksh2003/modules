
from azure.search.documents.models import VectorizedQuery
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

class AisearchVectorSearch():
    def __init__(self, config):
        self.config = config

        self._search_client = SearchClient(
            index_name = config.get('index_name'),
            credential=AzureKeyCredential(config.get("ai_search_key")),
            endpoint=config.get('ai_search_endpoint')
        )

    def vector_search(self, **kwargs):
        try:
            query_vector = kwargs.get('query_vector', None)
            k_nearest = kwargs.get('k_nearest', 2)
            selected_attributes = kwargs.get('select', None)

            if query_vector == None:
                return []
                        
            content_vector_query = VectorizedQuery(vector = query_vector, fields = 'chunk_vector', k_nearest_neighbors = k_nearest)
            result = list(self._search_client.search(
                select = selected_attributes,
                vector_queries = [content_vector_query]
            ))

             # Normalize the search results using the common model
            normalized_results = [
                {
                    "id":item["id"],
                    "content":item["content"],
                    "metadata":item.get("metadata",{}),
                    "score":item.get("@search.score", 0.0),
                } for item in result
            ]

            return normalized_results     
        except Exception as e:
            return []

    def get_by_id(self, id: str):
        try:
            result = self._search_client.get_document(id)
            return result
        except Exception as e:
            return []

    def contains_value_in_key(self, key: str, value: str):
        try:
            result = self._search_client.search(
                search_text='*',
                filter=f"search.in({key}, '{value}', ',')"
            )
            return result
        except Exception as e:
            return []