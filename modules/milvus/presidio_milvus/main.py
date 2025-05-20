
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

            # Ensure collection is loaded into memory
            collection.load()
            
            # Perform vector search
            results = collection.search(data=[query_vector], anns_field="chunk_vector", param={"metric_type": "L2"}, limit=k_nearest, output_fields=["content", "metadata"])
        

             # Normalize the search results using the common model
            normalized_results = [
                {
                    "id":item["id"],
                    "content":item.get("entity",{}).get("content", ""),
                    "metadata":item.get("entity",{}).get("metadata", {}),
                    "score":item.get("@search.score", 0.0),
                } for item in results[0]
            ]

            return normalized_results     
        except Exception as e:
            print("Error occured on MilvusVectorSearch.vector_search", e)
            return []
