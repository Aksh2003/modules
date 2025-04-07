from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosResourceNotFoundError, CosmosHttpResponseError
from .model import PromptDocumentItem, ChatDocumentItem, ConversationDocumentItem, UserChat, Appearance, User, Client
from .helper import get_current_datetime_utc, get_timestring, hash_password
from uuid import uuid4
from typing import List


class CosmosDBService:
    """Service to handle chat history operations in CosmosDB."""
    def __init__(self, config):
        print("COSMOSDB MODULE")
        self.client = CosmosClient(config["db_url"], credential=config["auth_key"])
        
        # Single database for all containers
        self.database = self.client.get_database_client(config["db_name"])
        
        # Get all containers from the single database
        self.chat_container = self.database.get_container_client("chats-container" if config["chat_db_container_client_name"] is None else config["chat_db_container_client_name"])
        self.prompt_container = self.database.get_container_client("prompts-container" if config["prompt_db_container_client_name"] is None else config["prompt_db_container_client_name"])
        self.user_container = self.database.get_container_client("users-container" if config["user_db_container_client_name"] is None else config["user_db_container_client_name"])
        self.client_container = self.database.get_container_client("clients-container" if config["client_db_container_client_name"] is None else config["client_db_container_client_name"])
        self.quicklink_container = self.database.get_container_client("quicklinks-container" if config["quicklink_db_container_name"] is None else config["quicklink_db_container_name"])
        
        print("CosmosDBService initialized successfully.")

    def create_chat(self, user_id: str, title: str, conversation: ConversationDocumentItem, chat_id: str = None):
        chat_id = chat_id if chat_id != None else str(uuid4()) 
           
        chat_document = ChatDocumentItem(
            id = chat_id,
            user_id = user_id,
            title = title,
            timestamp = get_timestring(get_current_datetime_utc()),
            last_updated= get_timestring(get_current_datetime_utc()),
            content = [conversation.model_dump(by_alias=True)]
        )

        self.chat_container.upsert_item(body=chat_document.model_dump(by_alias=True))
        return chat_id
    
    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        chat_document = self.get_chat(chat_id, user_id)
        chat_document.content.append(conversation)
        chat_document.last_updated = get_timestring(get_current_datetime_utc())

        self.chat_container.upsert_item(chat_document.model_dump(by_alias=True))
        return chat_id

    def update_chat(self, chat_document: ChatDocumentItem):
        self.chat_container.upsert_item(chat_document.model_dump(by_alias=True))

    def get_user_chats(self, user_id: str, limit: int = None, offset: int = None):
        query_string = f"SELECT c.id, c.title, c.timestamp, c.lastUpdated FROM c WHERE c.userId='{user_id}' ORDER BY c.lastUpdated DESC"
        
        if limit:
            query_string = f"{query_string} OFFSET {offset if offset != None else 0} LIMIT {limit}"
                

        result = self.chat_container.query_items(
            query=query_string,
            enable_cross_partition_query=True
        )
        
        return [UserChat(**item).model_dump() for item in result]

    
    def get_chat(self, chat_id: str, user_id: str) -> ChatDocumentItem:
        try: 
            result = self.chat_container.read_item(item=chat_id, partition_key=user_id)
            return ChatDocumentItem(**result)
        except CosmosResourceNotFoundError as err:
            return None
        except Exception as err:
            return None
        

    def create_prompt(self, prompt):
        """Create a new prompt in CosmosDB."""
        try:
             # Check if a prompt with the same name and content already exists
            prompts_list_with_current_prompt_name = [
            PromptDocumentItem(**item) for item in self.get_prompts_by_attributes(prompt.user_id,"promptName", prompt.prompt_name)
            ]
            
            if any(existing_prompt.version_id ==  prompt.version_id for existing_prompt in prompts_list_with_current_prompt_name):
                return {"status": "failed", "message": "A prompt with the same content already exists"}
            
            # Deactivate the currently active prompt (if any)
            query = f"SELECT * FROM c WHERE c.promptName = @promptName AND c.isCurrent = true AND c.promptType = @promptType"
            result = list(self.prompt_container.query_items(
                query=query,
                parameters=[{"name": "@promptName", "value": prompt.prompt_name}, {"name": "@promptType", "value": prompt.prompt_type}],
                enable_cross_partition_query=True
            ))
            active_prompt = result[0] if result else None

            if active_prompt:
                active_prompt_id = active_prompt['id']
                self.set_prompt_status(active_prompt['userId'], active_prompt_id,False)

            # Insert the new prompt
            self.prompt_container.upsert_item(prompt.model_dump(by_alias=True))
            return {"status": "success", "data": prompt, "message": "Prompt created successfully"}
        
        except CosmosHttpResponseError as e:
            return {"status": "failed", "message": "Database error occurred"}

    def get_prompts(self, user_id:str, limit: int = None, offset: int = 0):
        """Fetch prompts with pagination."""
        result = list(self.prompt_container.query_items(
        query=f"SELECT * FROM c WHERE c.userId = @userId",
        parameters=[{"name": "@userId", "value": user_id}],
        enable_cross_partition_query=True
        ))
        return [PromptDocumentItem(**item).model_dump() for item in result]

    def get_prompt_by_id(self, user_id:str, prompt_id: str):
        """Fetch a prompt by ID."""
        try:
            query = f"SELECT * FROM c WHERE c.id = @id"
            result = list(self.prompt_container.query_items(
               query=query,
               parameters=[{"name": "@id", "value": prompt_id}],
               enable_cross_partition_query=True 
            ))
            if result:
                return result[0] if result else None
        except CosmosResourceNotFoundError:
            return None

    def set_prompt_status(self, user_id:str,prompt_id: str, is_current: bool):
        """Update prompt status."""
        #  If setting as current, deactivate the existing active prompt with the same name
        if(is_current):
            current_prompt = self.get_prompt_by_id(user_id, prompt_id)
            active_prompt = self.get_active_prompt(current_prompt['promptName'],current_prompt["promptType"])
            if(active_prompt):
                self.set_prompt_status(active_prompt['userId'],active_prompt['id'],False)
            else:
                return {"status": "failed", "message": "Atleast one prompt must be active under this category."}
        # Update the current prompt's status and timestamp
        query = "SELECT * FROM c WHERE c.id = @id"
        result = list(self.prompt_container.query_items(
            query=query,
            parameters=[{"name": "@id", "value": prompt_id}],
            enable_cross_partition_query=True
        ))

        if not result:
            return None  

        prompt_data = result[0]  

        prompt_data["isCurrent"] = is_current
        
        updated_item = self.prompt_container.replace_item(item=prompt_data["id"], body=prompt_data)

        return PromptDocumentItem(**updated_item)

    def get_prompts_by_attributes(self, user_id:str, attribute: str, value: str):
        query = f"SELECT * FROM c WHERE c.{attribute} = @value AND c.userId = @userId"

        result = self.prompt_container.query_items(
            query=query,
            parameters=[{"name": "@value", "value": value}, {"name": "@userId", "value": user_id}],
            enable_cross_partition_query=True
        )
        return [PromptDocumentItem(**item).model_dump() for item in result]

    def get_active_prompt(self, promptName: str, promptType:str):
        query = f"SELECT * FROM c WHERE c.promptName = @promptName AND c.isCurrent = true AND c.promptType = @promptType"
        result = list(self.prompt_container.query_items(
            query=query,
            parameters=[{"name": "@promptName", "value": promptName},{"name": "@promptType", "value": promptType}],
            enable_cross_partition_query=True
        ))
        if(len(result)>0):
            return result[0]
        else:
            return None
    
    def get_active_prompts_all_types(self, user_id: str):
        """Fetch one active prompt for each type for a user."""
        prompt_types = ["chat", "summary", "contextual-query", "guard-rails"]
        active_prompts = []

        for prompt_type in prompt_types:
            query = f"SELECT * FROM c WHERE c.user_id = @userId AND c.prompt_type = @promptType AND c.isCurrent = true"
            result = list(self.prompt_container.query_items(
                query=query,
                parameters=[
                    {"name": "@userId", "value": user_id},
                    {"name": "@promptType", "value": prompt_type}
                ],
                enable_cross_partition_query=True
            ))
            if result:
                active_prompts.append(result[0])
        return active_prompts
        
    def get_active_prompt_for_user(self, promptName: str, user_id:str):
        query = f"SELECT * FROM c WHERE c.promptName = @promptName AND c.isCurrent = true AND c.userId = @userId"
        result = list(self.prompt_container.query_items(
            query=query,
            parameters=[
            {"name": "@promptName", "value": promptName},
            {"name": "@userId", "value": user_id}
            ],
            enable_cross_partition_query=True
        ))
        if len(result) > 0:
            return result[0]
        else:
            return None

    def delete_prompt(self, prompt_id: str, prompt_name: str):
        """Delete a prompt."""
        self.prompt_container.delete_item(item=prompt_id, partition_key=prompt_name)
        return prompt_id
    

    def get_all_clients(self):
        """Fetch all clients from Cosmos DB"""
        try:
            query = "SELECT * FROM c"
            clients = []
            
            response = list(self.client_container.query_items(
                query=query,
                enable_cross_partition_query=True 
            ))
            
            for item in response:
                clients.append(Client(**item))
            
            return clients

        except CosmosHttpResponseError as err:
            raise ValueError(f"Error while fetching all clients: {str(err)}")
    
    def get_user_by_email(self, user_email: str):
        """Fetch a user by email."""
        try:
            query = f"SELECT * FROM c WHERE c.email = @user_email"
            parameters = [{"name": "@user_email", "value": user_email}]
            
            items = list(self.user_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True 
            ))

            user = User(**items[0])
            return user if user else None
        except Exception as err:
            raise err
        
    def get_client_by_id(self, client_id: str):
        """Fetch a client by client ID from CosmosDB."""
        try:
            query = f"SELECT * FROM c WHERE c.client_id = @client_id"
            parameters = [{"name": "@client_id", "value": client_id}]
            
            items = list(self.client_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=False
            ))
            client = Client(**items[0])
            if client:
                return client
            else:
                raise ValueError(f"Client with ID {client_id} not found")
        except CosmosHttpResponseError as err:
            raise err
        
    def create_client_user(self, client_id: str, client_name: str, appearance: Appearance, light_theme_logo: bytes, dark_theme_logo: bytes, embedding_llm_provider: str, vectordb_type: str, chat_llm_provider: str, users: List[User]):
        """Create client and associated users in CosmosDB."""
        try:
            # Create client object
            client_item = {
                "id": client_id,
                "client_id": client_id,
                "client_name": client_name,
                "theme": appearance.theme,
                "primary_light_color": appearance.colors.primary_light,
                "primary_dark_color": appearance.colors.primary_dark,
                "embedding_llm_provider": embedding_llm_provider,
                "vectordb_type": vectordb_type,
                "chat_llm_provider": chat_llm_provider,
                "light_theme_logo": light_theme_logo,
                "dark_theme_logo": dark_theme_logo,
                "vector_index_name": client_id
            }
            # Add the client item to CosmosDB
            self.client_container.create_item(client_item)

            # Create user items and add to the users container
            for user in users:
                user_item = {
                    "id": str(uuid4()),
                    "user_id": str(uuid4()),
                    "client_id": client_id,
                    "username": user.username,
                    "email": user.email,
                    "password": hash_password(user.password)
                }
                self.user_container.create_item(user_item)

            return client_item["id"]

        except CosmosHttpResponseError as err:
            raise err
        


    def get_quick_links_by_userid(self, user_id: str):
        """Fetch all quick links for a given user ID from Cosmos DB."""
        try:
            query = f"SELECT * FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]
            items = list(self.quicklink_container.query_items(query=query, parameters=parameters, enable_cross_partition_query=True))

            quick_links = []
            for item in items:
                quick_links.append({
                    "id": item["id"],
                    "userId": item["user_id"],
                    "linkTitle": item["link_title"],
                    "linkDescription": item["link_description"],
                    "prompt": item["prompt"],
                    "createdAt": str(item["created_at"]),
                    "createdBy": item["created_by"],
                })
            return quick_links
        except Exception as e:
            print(f"Error fetching quick links: {e}")
            raise

    def get_quick_link_by_linkid(self, link_id: str, user_id: str):
        """Fetch a quick link by its ID and user ID from Cosmos DB."""
        try:
            # Using link_id and user_id as partition key
            item = self.quicklink_container.read_item(item=link_id, partition_key=user_id)
            
            return {
                "id": item["id"],
                "userId": item["user_id"],
                "linkTitle": item["link_title"],
                "linkDescription": item["link_description"],
                "prompt": item["prompt"],
                "createdAt": str(item["created_at"]),
                "createdBy": item["created_by"],
            }
        except Exception as e:
            print(f"Error fetching quick link by ID: {e}")
            raise

    def create_quick_link(self, data: dict):
        """Create a new quick link in Cosmos DB."""
        try:
            link_id = str(uuid4()) 

            quick_link_item = {
                "id": link_id,
                "user_id": data["userId"], 
                "link_title": data["linkTitle"],
                "link_description": data["linkDescription"],
                "prompt": data["prompt"],
                "created_at": data["createdAt"],
                "created_by": data["createdBy"],
            }

            self.quicklink_container.create_item(quick_link_item)

            return quick_link_item

        except CosmosHttpResponseError as err:
            raise Exception(f"Error creating quick link: {err}")

    def update_quick_link(self, link_id: str,  data: dict):
        """Update an existing quick link by its ID and partition key (user_id)."""
        try:
            # Fetch the existing document
            existing_item = self.quicklink_container.read_item(item=link_id, partition_key=data["userId"])

            # Update only the provided fields
            if "linkTitle" in data:
                existing_item["link_title"] = data["linkTitle"]
            if "linkDescription" in data:
                existing_item["link_description"] = data["linkDescription"]
            if "prompt" in data:
                existing_item["prompt"] = data["prompt"]
            if "createdAt" in data:
                existing_item["created_at"] = data["createdAt"]
            if "createdBy" in data:
                existing_item["created_by"] = data["createdBy"]

            # Replace the item with updated fields
            self.quicklink_container.replace_item(item=existing_item["id"], body=existing_item)

            return existing_item

        except CosmosHttpResponseError as err:
            raise Exception(f"Error updating quick link: {err}")