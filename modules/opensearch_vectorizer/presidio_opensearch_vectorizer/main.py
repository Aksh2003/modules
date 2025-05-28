from opensearchpy import OpenSearch, RequestsHttpConnection
from opensearchpy.helpers import bulk

class OpensearchVectorizer:
    def __init__(self, config: dict):
        """
        Initializes the OpensearchVectorizer with the given configuration.
        
        :param config: A dictionary containing configuration values for AWS Open Search.
        """
        self.config = config
        self.open_search_client = OpenSearch(
            hosts=[{"host": config["host"], "port": 443}],
            http_auth=(config["username"], config["password"]), 
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
        )

    def _map_field_type(self, field_type: str):
        """
        Maps custom field types to OpenSearch field types.
        
        :param field_type: The custom field type as a string.
        :return: A dictionary representing the OpenSearch field type.
        """
        aws_mapping = {
            "String": {"type": "keyword"},
            "Int32": {"type": "integer"},
            "Int64": {"type": "long"},
            "Double": {"type": "double"},
            "Boolean": {"type": "boolean"},
            "DateTimeOffset": {"type": "date"},
            "GeographyPoint": {"type": "geo_point"},
            "CollectionString": {"type": "keyword"},  
            "CollectionInt32": {"type": "integer"},  
            "CollectionDouble": {"type": "double"},
            "CollectionBoolean": {"type": "boolean"},
            "CollectionDateTimeOffset": {"type": "date"},
            "VectorEmbedding": {"type": "knn_vector", "dimension": 1536}
        }
        return aws_mapping.get(field_type)

    def create_or_update_index(self, metadata_fields: list = None):
        """
        Creates or updates an OpenSearch index with k-NN vector search capabilities.

        :param metadata_fields: (Optional) A list of dictionaries containing metadata field definitions.
        """
        index_name = self.config["index_name"]
        if not self.open_search_client.indices.exists(index=index_name):
            # Define metadata fields dynamically
            metadata_properties = {}
            if metadata_fields:
                for field in metadata_fields:
                    mapped_type = self._map_field_type(field["type"])
                    if mapped_type:
                        metadata_properties[field["name"]] = mapped_type
                    elif field["type"] == "ComplexType":
                        metadata_properties[field["name"]] = {
                            "type": "object",
                            "properties": {sub_field["name"]: self._map_field_type(sub_field["type"]) for sub_field in field["fields"]}
                        }
            
            # Define index mappings
            index_body = {
                "settings": {
                    "index": {
                        "knn": True,
                        "number_of_shards": 1,
                        "number_of_replicas": 1
                    }
                },
                "mappings": {
                    "properties": {
                        "id": {"type": "keyword"},
                        "content": {"type": "text"},
                        "chunk_vector": {
                            "type": "knn_vector",
                            "dimension": 1536,
                            "method": {
                                "name": "hnsw",
                                "space_type": "cosinesimil"
                            }
                        }
                    }
                }
            }
            
            # Add metadata properties if available
            if metadata_properties:
                index_body["mappings"]["properties"]["metadata"] = {
                    "type": "object",
                    "properties": metadata_properties
                }

            self.open_search_client.indices.create(index=index_name, body=index_body)
            print(f"Created index with k-NN enabled: {index_name}")

    # get all documents from the index
    def get_all_documents(self, metadata_filter: dict = None):
        """
        Retrieves all documents from the AWS Open Search index.
        
        :return: A list of documents from the index.
        """
        index_name = self.config["index_name"]
        if metadata_filter:
            metadata_fields = metadata_filter.keys()
            filter = {}
            for metadata_field in metadata_fields:
                field = "metadata." + metadata_field
                filter[field] = metadata_filter[metadata_field]
            query = {
                "query": {
                    "match": filter
                }
            }
        else:
            query = {
                "query": {
                    "match_all": {}
                }
            }
        response = self.open_search_client.search(index=index_name, body=query)
        return response["hits"]["hits"]
        

    def store_documents(self, documents: list):
        """
        Stores a document in the AWS Open Search index.
        
        :param document: A dictionary representing the document to be stored.
        """
        index_name = self.config["index_name"]
        bulk_data = [
            {
                "_index": index_name,
                "_id": doc["id"],
                "_source": doc
            }
            for doc in documents
        ]
        bulk(self.open_search_client, bulk_data)
        print(f"Stored document in index '{index_name}")

    def delete_documents(self, document_ids: list):
        """
        Deletes documents from the AWS Open Search index.
        
        :param document_ids: A list of document IDs to be deleted.
        """
        index_name = self.config["index_name"]
        for doc_id in document_ids:
            self.open_search_client.delete(index=index_name, id=doc_id)
            print(f"Deleted document with ID '{doc_id}' from index '{index_name}'")