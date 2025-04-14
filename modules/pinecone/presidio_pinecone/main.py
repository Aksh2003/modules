from pinecone import Pinecone
from typing import List, Dict, Any, Optional

class PineconeVectorSearch:
    def __init__(self, config):
        """
        Initialize Pinecone vector search with configuration.
        
        :param config: Dictionary containing Pinecone configuration
        Expected config keys:
        - api_key: Pinecone API key
        - index_name: Name of the Pinecone index
        """
        self.config = config
        
        # Ensure index_name is a string
        if "index_name" not in config:
            raise ValueError("index_name is required in config")
        
        if not isinstance(config["index_name"], str):
            self.config["index_name"] = str(config["index_name"])
        
        # Initialize with v2 SDK
        self.pc = Pinecone(api_key=config["api_key"])
        
        # Verify index exists before connecting
        index_names = [idx["name"] for idx in self.pc.list_indexes()]
        print(f"Available indexes: {index_names}")
        
        if self.config["index_name"] not in index_names:
            raise ValueError(f"Index '{self.config['index_name']}' does not exist. Please create it first using PineconeVectorizer.")
        
        self.index = self.pc.Index(self.config["index_name"])

    def vector_search(self, **kwargs):
        """
        Perform vector similarity search in Pinecone.
        
        :param kwargs: Expected parameters:
            - query_vector: The vector to search for
            - k_nearest: Number of nearest neighbors to return (default: 3)
            - select: Optional list of fields to return (not used in Pinecone)
        :return: List of normalized search results
        """
        try:
            query_vector = kwargs.get('query_vector', None)
            k = kwargs.get('k_nearest', 3)
            namespace = self.config["index_name"]

            if not query_vector:
                return []
            
            search_response = self.index.query(
                vector=query_vector,
                top_k=k,
                include_metadata=True,
                namespace=namespace
            )

            print(search_response)

            # Normalize the search results to match OpenSearch/AiSearch format
            normalized_results = [
                {
                    "id": match.id,
                    "content": match.metadata.get("content", ""),
                    "metadata": {k: v for k, v in match.metadata.items() if k != "content"},
                    "score": match.score,
                } for match in search_response.matches
            ]
            print(normalized_results)

            return normalized_results

        except Exception as e:
            print(f"Error during vector search: {e}")
            return []

    def get_by_id(self, id: str):
        """
        Fetch a document from Pinecone by ID.
        
        :param id: The document ID to fetch
        :return: The document if found, None otherwise
        """
        try:
            # Always use index name as namespace
            namespace = self.config["index_name"]
            
            response = self.index.fetch(ids=[id], namespace=namespace)
            print(response)
            
            # Updated to handle object-style response
            if hasattr(response, 'vectors') and id in response.vectors:
                vector_data = response.vectors[id]
                return {
                    "id": id,
                    "content": vector_data.metadata.get("content", ""),
                    "metadata": {k: v for k, v in vector_data.metadata.items() if k != "content"},
                    "vector": vector_data.values
                }
            return None
        except Exception as e:
            print(f"Error fetching document by ID: {e}")
            return None

    def contains_value_in_key(self, key: str, value: str):
        """
        Search for documents where a specific key contains a value.
        Note: Pinecone doesn't support direct metadata filtering like OpenSearch/AiSearch,
        so this is implemented as a basic metadata scan.
        
        :param key: The metadata key to search in
        :param value: The value to search for
        :return: List of matching documents
        """
        try:
            # Always use index name as namespace
            namespace = self.config["index_name"]
            
            # Fetch all vectors (note: this is not efficient for large datasets)
            # In production, you might want to implement pagination or use a different approach
            response = self.index.query(
                vector=[0] * 1536,  # Updated to match vectorizer dimension
                top_k=10000,
                include_metadata=True,
                namespace=namespace
            )
            
            print(f"Query response: {response}")
            print(f"Number of matches: {len(response.matches)}")
            
            # Print all metadata to debug
            for i, match in enumerate(response.matches):
                print(f"Match {i+1} ID: {match.id}")
                print(f"Match {i+1} metadata: {match.metadata}")
            
            # Filter results where metadata[key] contains value
            matching_results = []
            for match in response.matches:
                metadata_value = match.metadata.get(key)
                print(f"Checking {match.id} - {key}: {metadata_value}")
                
                if metadata_value:
                    if isinstance(metadata_value, str) and value in metadata_value:
                        matching_results.append({
                            "id": match.id,
                            "content": match.metadata.get("content", ""),
                            "metadata": {k: v for k, v in match.metadata.items() if k != "content"}
                        })
                    elif isinstance(metadata_value, (list, tuple)) and value in metadata_value:
                        matching_results.append({
                            "id": match.id,
                            "content": match.metadata.get("content", ""),
                            "metadata": {k: v for k, v in match.metadata.items() if k != "content"}
                        })
            
            return matching_results

        except Exception as e:
            print(f"Error searching metadata: {e}")
            return [] 