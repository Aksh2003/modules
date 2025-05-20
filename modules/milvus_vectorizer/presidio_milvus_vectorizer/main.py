from pymilvus import connections, Collection, FieldSchema, CollectionSchema, has_collection, DataType, IndexType

class MilvusVectorizer:
    """
    A class to handle vector storage in Milvus.
    
    This class manages the creation and updating of a vector index, as well as storing documents
    into a Milvus index with vector representations.
    """
    
    def __init__(self, config: dict):
        """
        Initializes the MilvusVectorizer with the given configuration.
        
        :param config: A dictionary containing configuration values for Milvus.
        """
        self.config = config
        connections.connect(alias="default", host=config["host"], port=config["port"])
        if not connections.has_connection("default"):
            print("Failed to connect to Milvus server.")
    
    def create_or_update_index(self):
        """
        Creates a collection in Milvus if it doesn't exist.
        """
        collection_name = self.config["collection_name"]
        if not has_collection(collection_name):
            schema = CollectionSchema(fields=[
                FieldSchema(name="chunk_vector", dtype=DataType.FLOAT_VECTOR, dim=1536),
                FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=100, is_primary=True),
                FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=10000, is_primary=False),
                FieldSchema(name="metadata", dtype=DataType.JSON, is_primary=False)
            ], description="Collection for storing documents with vectors")
            collection = Collection(name=collection_name, schema=schema)
            print(f"Created collection '{collection_name}'")
        else:
            collection = Collection(name=collection_name)
            print(f"Collection '{collection_name}' already exists")
        
        # Create index if not already created
        if not collection.has_index():
            index_param = {"index_type": IndexType.FLAT, "metric_type": "L2", "params": {"nlist": 16384}}
            collection.create_index(field_name="chunk_vector", index_params=index_param)
            print(f"Created index for collection '{collection_name}'")
        else:
            print(f"Index already exists for collection '{collection_name}'")
   
    def store_documents(self, documents: list):
        """
        Stores a document in the Milvus Collection.
        
        :param document: A dictionary representing the document to be stored.
        """
        collection_name = self.config["collection_name"]
        collection = Collection(name=collection_name)
        vectors = [item['chunk_vector'] for item in documents]
        ids = [item['id'] for item in documents]
        attributes = [{'content': item['content'], 'metadata': item['metadata']} for item in documents]
        collection.insert(data=documents)
        print(f"Stored document in collection '{collection_name}")
