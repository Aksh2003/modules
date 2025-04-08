from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (    
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    ComplexField,
    SimpleField,
    AzureOpenAIVectorizer,
    AzureOpenAIVectorizerParameters,
    SearchIndex
)


class AisearchVectorizer:
    """
    A class to handle vector storage and retrieval in Azure AI Search.
    
    This class manages the creation and updating of a vector index, as well as storing documents
    into an Azure AI Search index with vector representations.
    """
    
    def __init__(self, config: dict):
        """
        Initializes the AisearchVectorizer with the given configuration.
        
        :param config: A dictionary containing configuration values for Azure AI Search and OpenAI.
        """
        self.config = config
        self.search_index_client = SearchIndexClient(
            endpoint=config["ai_search_endpoint"], 
            credential=AzureKeyCredential(config["ai_search_key"])
        )
        self.search_client = SearchClient(
            endpoint=self.config["ai_search_endpoint"],
            index_name=self.config["index_name"],
            credential=AzureKeyCredential(self.config["ai_search_key"])
        )
    
    def _map_field_type(self, field_type: str):
        """
        Maps a string field type to Azure SearchFieldDataType.

        :param field_type: The field type as a string.
        :return: The corresponding SearchFieldDataType.
        """
        mapping = {
            "String": SearchFieldDataType.String,
            "Int32": SearchFieldDataType.Int32,
            "Int64": SearchFieldDataType.Int64,
            "Double": SearchFieldDataType.Double,
            "Boolean": SearchFieldDataType.Boolean,
            "DateTimeOffset": SearchFieldDataType.DateTimeOffset,
            "GeographyPoint": SearchFieldDataType.GeographyPoint,
            "CollectionString": SearchFieldDataType.Collection(SearchFieldDataType.String),
            "CollectionInt32": SearchFieldDataType.Collection(SearchFieldDataType.Int32),
            "CollectionDouble": SearchFieldDataType.Collection(SearchFieldDataType.Double),
            "CollectionBoolean": SearchFieldDataType.Collection(SearchFieldDataType.Boolean),
            "CollectionDateTimeOffset": SearchFieldDataType.Collection(SearchFieldDataType.DateTimeOffset),
            "VectorEmbedding": SearchFieldDataType.Collection(SearchFieldDataType.Single),
        }
        return mapping.get(field_type, None)

    def create_or_update_index(self, metadata_fields: list = None):
        """
        Creates or updates an Azure AI Search index with vector search capabilities.
        
        :param metadata_fields: A list of dictionaries containing metadata field definitions.
        """
        vector_search = VectorSearch(      
            algorithms=[  
                HnswAlgorithmConfiguration(name="hnsw"),
            ],
            vectorizers=[
                AzureOpenAIVectorizer(
                    vectorizer_name="textVectorizer",
                    kind="azureOpenAI",
                    parameters=AzureOpenAIVectorizerParameters(
                        resource_url=self.config["openai_endpoint"],
                        api_key=self.config["openai_key"],
                        deployment_name=self.config["model_deployment_name"],
                        model_name=self.config["model_name"],
                    ),
                ),
            ],
            profiles=[
                VectorSearchProfile(
                    name="hnswProfile",
                    algorithm_configuration_name="hnsw",
                    vectorizer_name="textVectorizer",
                )
            ],
        )

        # Define metadata fields
        metadata_search_fields = []
        if metadata_fields:
            for field in metadata_fields:
                mapped_type = self._map_field_type(field["type"])
                if mapped_type:
                    metadata_search_fields.append(SearchField(name=field["name"], type=mapped_type))
                elif field["type"] == "ComplexType":
                    metadata_search_fields.append(SearchField(name=field["name"], type=SearchFieldDataType.ComplexType, fields=field["fields"]))

        # Define index fields
        search_fields = [
            SearchField(name="id", type=SearchFieldDataType.String, key=True),
            SearchField(name="content", type=SearchFieldDataType.String),
            SearchField(
                name="chunk_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                vector_search_dimensions=1536,
                vector_search_profile_name="hnswProfile"
            )
             ,
                ComplexField(  # Add metadata as a complex field
                name="metadata",
                fields=[
                    SimpleField(name="filename", type=SearchFieldDataType.String),
                    SimpleField(name="source", type=SearchFieldDataType.String),

                ]
            )
        ]

        if metadata_search_fields:
            search_fields.append(SearchField(name="metadata", type=SearchFieldDataType.ComplexType, fields=metadata_search_fields))

        # Create or update the index
        index = SearchIndex(name=self.search_client._index_name, fields=search_fields, vector_search=vector_search)
        self.search_index_client.create_or_update_index(index)
        print(f'Index "{self.search_client._index_name}" created or updated')
    
    def store_documents(self, documents: list):
        """
        Stores a document in the Azure AI Search index.
        
        :param document: A dictionary representing the document to be stored.
        """
        self.search_client.upload_documents(documents)
        print(f"Stored document in index '{self.search_client._index_name}'")
