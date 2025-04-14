from pinecone import Pinecone, ServerlessSpec
import time
import os

class PineconeVectorizer:
    def __init__(self, config: dict):
        """
        Initializes the PineconeVectorizer with the given configuration.
        
        :param config: A dictionary containing configuration values for Pinecone.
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
          
        
        # Initialize pinecone with SDK
        api_key = config.get("api_key") or os.environ.get("PINECONE_API_KEY")
        if not api_key:
            raise ValueError("Pinecone API key is required")
            
        self.pc = Pinecone(api_key=api_key)
        
        # Check if index exists
        index_names = [idx["name"] for idx in self.pc.list_indexes()]
        print(f"Available indexes: {index_names}")
        
        if self.config["index_name"] in index_names:
            print(f"Found existing index: {self.config['index_name']}")
            self.index = self.pc.Index(self.config["index_name"])
        else:
            print(f"Index {self.config['index_name']} not found - will create it first")
            self.index = None
            # Create the index immediately
            self.create_or_update_index()
        
        # Wait for index to initialize if needed
        if self.index is None:
            self.index = self.pc.Index(self.config["index_name"])

    def _map_field_type(self, field_type: str):
        """
        Maps custom field types to Pinecone metadata types.
        
        :param field_type: The custom field type as a string.
        :return: The corresponding Pinecone field type.
        """
        pinecone_mapping = {
            "String": str,
            "Int32": int,
            "Int64": int,
            "Double": float,
            "Boolean": bool,
            "DateTimeOffset": str,
            "GeographyPoint": dict,
            "CollectionString": list,
            "CollectionInt32": list,
            "CollectionDouble": list,
            "CollectionBoolean": list,
            "CollectionDateTimeOffset": list
        }
        return pinecone_mapping.get(field_type)

    def create_or_update_index(self, metadata_fields: list = None):
        """
        Creates or updates a Pinecone index.

        :param metadata_fields: (Optional) A list of dictionaries containing metadata field definitions.
        """
        try:
            index_names = [idx["name"] for idx in self.pc.list_indexes()]
            if self.config["index_name"] not in index_names:
                # Create a new serverless index with cloud/region from config or defaults
                cloud = self.config.get("cloud", "aws")
                region = self.config.get("region", "us-east-1")
                
                print(f"Creating new serverless index '{self.config['index_name']}' on {cloud} in {region}")
                
                # Create with specified cloud and region
                spec = ServerlessSpec(cloud=cloud, region=region)
                
                # Explicitly convert the index name to string
                self.pc.create_index(
                    name=str(self.config["index_name"]),  # Make sure it's a string here
                    dimension=1536,
                    metric="cosine",
                    spec=spec
                )
                print(f"Created Pinecone serverless index: {self.config['index_name']} on {cloud}")
                
                # Get the newly created index
                self.index = self.pc.Index(self.config["index_name"])
            else:
                print(f"Index '{self.config['index_name']}' already exists")
                if self.index is None:
                    self.index = self.pc.Index(self.config["index_name"])
        except Exception as e:
            print(f"Error creating index: {e}")
            print("\nIf you're having problems with cloud provider, you might need to try another region or cloud:")
            print("E.g., cloud=\"gcp\", region=\"gcp-starter\"")
            raise

    def store_documents(self, documents: list):
        """
        Stores documents in the Pinecone index.
        
        :param documents: A list of dictionaries representing the documents to be stored.
        Each document should have: id, content, chunk_vector (embedding), and optional metadata.
        """
        if not documents:
            print("No documents to store")
            return
            
        vectors_to_upsert = []
        
        # Use index name as namespace instead of getting it from documents
        namespace = self.config["index_name"]
        
        print(f"Preparing to store {len(documents)} documents in namespace '{namespace}'")
        
        for doc in documents:
            vector_data = {
                "id": doc["id"],
                "values": doc["chunk_vector"],
                "metadata": {
                    "content": doc["content"]
                }
            }
            
            # Add metadata if present
            if "metadata" in doc:
                vector_data["metadata"].update(doc["metadata"])
                
            vectors_to_upsert.append(vector_data)

        # Upsert in batches of 100 (Pinecone's recommended batch size)
        batch_size = 100
        for i in range(0, len(vectors_to_upsert), batch_size):
            batch = vectors_to_upsert[i:i + batch_size]
            try:
                print(f"Upserting batch of {len(batch)} vectors...")
                self.index.upsert(vectors=batch, namespace=namespace)
                print(f"Batch upsert successful")
            except Exception as e:
                print(f"Error during batch upsert: {e}")
                raise
        
        print(f"Stored {len(documents)} documents in index '{self.config['index_name']}' under namespace '{namespace}'")
        
        # Wait a moment for indexing to begin
        time.sleep(1)