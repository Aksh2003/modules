
from pymilvus import connections, Collection

class MilvusVectorSearch():
    def __init__(self, config):
        """
        Initializes the MilvusVectorSearch with the given configuration.
        
        :param config: A dictionary containing configuration values for Milvus.
        """
        self.config = config
        connections.connect(alias="default", host=config["host"], port=config["port"])
        if not connections.has_connection("default"):
            print("Failed to connect to Milvus server.")

    def vector_search(self, **kwargs):
        try:
            query_vector = kwargs.get('query_vector', None)
            k_nearest = kwargs.get('k_nearest', 7)
            selected_attributes = kwargs.get('select', None)

            if query_vector == None:
                return []

            collection_name = self.config["collection_name"]
            collection = Collection(name=collection_name)
            
            # Perform vector search
            results = collection.search(vectors=[query_vector], top_k=k_nearest)
            
            # Extract document IDs and distances
            ids = results.id_array[0]
            distances = results.distance_array[0]
            
            print(results)
        

             # Normalize the search results using the common model
            normalized_results = [
                {
                    "id":item["id"],
                    "content":item["content"],
                    "metadata":item.get("metadata",{}),
                    "score":item.get("@search.score", 0.0),
                } for item in results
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