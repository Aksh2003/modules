import json
from typing import Any, Dict, List, Optional
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth
import boto3

class OpensearchVectorSearch():
    def __init__(self, config):
        self.config = config

        self.client = OpenSearch(
        hosts=[{"host": config["host"], "port": 443}],
        http_auth=(config["username"], config["password"]), 
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        )

    def vector_search(self, **kwargs):
        try:
            query_vector = kwargs.get('query_vector', None)
            k = kwargs.get('k_nearest', 3)
            user = kwargs.get('user_name', "")

            if not query_vector:
                return []
            
            search_query = {
                "size": k,
                "query": {
                    "bool": {
                        "must": {
                            "knn": {
                                "chunk_vector": {
                                    "vector": query_vector,
                                    "k": k
                                }
                            }
                        },
                        "filter": {
                            "bool": {
                                "should": [
                                    {"match_phrase": {"metadata.permission_user_emails": ["All"]}},
                                    {"match_phrase": {"metadata.permission_user_emails": user}}
                                ],
                                "minimum_should_match": 1
                            }
                        }
                    }
                }
            }
            # fetch from index name db
            response = self.client.search(index=self.config["index_name"], body=search_query)

            # Normalize the search results using the common model

            normalized_results = [
            {
                "id": doc["_id"],
                "content": doc["_source"].get("content", ""),
                "metadata": doc["_source"].get("metadata", {}),
                "score": doc.get("_score", 0.0),
            } for doc in response["hits"]["hits"]
            ]  
            return normalized_results

        except Exception as e:
            print(f"Error in vector_serarch", e)
            return []
    
    '''This function is not in use'''
    def get_by_id(self, id: str):
        """
        Fetch a document from OpenSearch by ID.
        """
        try:
            response = self.client.get(index=self.index_name, id=id)
            return response["_source"]

        except Exception as e:
            return None

    '''This function is not in use'''
    def contains_value_in_key(self, key: str, value: str):
        """
        Checks if a given value exists in a specified key within OpenSearch.
        """
        try:
            search_query = {
                "query": {
                    "match": {
                        key: value,
                    }
                }
            }

            response = self.client.search(index=self.index_name, body=search_query)
            return [doc["_source"] for doc in response["hits"]["hits"]]

        except Exception as e:
            return []
