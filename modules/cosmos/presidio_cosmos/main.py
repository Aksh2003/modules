from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosResourceNotFoundError, CosmosHttpResponseError
from .model import PromptDocumentItem, ChatDocumentItem, ConversationDocumentItem, UserChat, Appearance, User, Client
from .helper import get_current_datetime_utc, get_timestring, hash_password, transform_model_data
from uuid import uuid4
from typing import List
import uuid

class CosmosDBService:
    """Service to handle chat history operations in CosmosDB."""
    def __init__(self, config):
        print("COSMOSDB MODULE")
        self.config = config
        self.client = CosmosClient(config["db_url"], credential=config["auth_key"])
        
        # Single database for all containers
        self.database = self.client.get_database_client(config["db_name"])
        
        # Get all containers from the single database
        self.chat_container = self.database.get_container_client("chats-container" if config["chat_db_container_client_name"] is None else config["chat_db_container_client_name"])
        self.prompt_container = self.database.get_container_client("prompts-container" if config["prompt_db_container_client_name"] is None else config["prompt_db_container_client_name"])
        self.user_container = self.database.get_container_client("users-container" if config["user_db_container_client_name"] is None else config["user_db_container_client_name"])
        self.client_container = self.database.get_container_client("clients-container" if config["client_db_container_client_name"] is None else config["client_db_container_client_name"])
        self.quicklink_container = self.database.get_container_client("quicklinks-container" if config["quicklink_db_container_name"] is None else config["quicklink_db_container_name"])
        
    def sharepoint_container_instance(self):
        if not hasattr(self, "sharepoint_container"):
            self.sharepoint_container = self.database.get_container_client("sharepoint-container" if self.config["sharepoint_db_container_name"] is None else self.config["sharepoint_db_container_name"])
        return self.sharepoint_container

    def create_chat(self, user_id: str, title: str, conversation: ConversationDocumentItem, chat_id: str = None):
        chat_id = chat_id if chat_id != None else str(uuid4()) 
        content = transform_model_data(conversation)
        
        chat_document = ChatDocumentItem(
            id = chat_id,
            user_id = user_id,
            title = title,
            timestamp = get_timestring(get_current_datetime_utc()),
            last_updated= get_timestring(get_current_datetime_utc()),
            content = [content.model_dump(by_alias=True)]
        )
        self.chat_container.upsert_item(body=chat_document.model_dump(by_alias=True))
        return chat_id
    
    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        chat_document = self.get_chat(chat_id, user_id)
        value = transform_model_data(conversation)
        chat_document.content.append(value)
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

    def set_prompt_status(self, user_id: str, prompt_id: str, is_current: bool):
        # Retrieve the prompt by ID
        current_prompt = self.get_prompt_by_id(user_id, prompt_id)
        if not current_prompt:
            return {"status": "failed", "message": "Prompt not found"}

        # If setting as current, deactivate all other prompts of the same type
        if(is_current):
            query = f"SELECT * FROM c WHERE c.promptType = @type"
            active_prompts = list(self.prompt_container.query_items(
               query=query,
               parameters=[{"name": "@type", "value": current_prompt["promptType"]}],
               enable_cross_partition_query=True 
            ))
            if active_prompts:
                for active_prompt in active_prompts:
                    active_prompt["isCurrent"] = False
                    self.prompt_container.replace_item(item=active_prompt["id"], body=active_prompt)

        # Set the target prompt's status
        current_prompt["isCurrent"]  = is_current
        updated_item = self.prompt_container.replace_item(item=current_prompt["id"], body=current_prompt)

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
            query = f"SELECT * FROM c WHERE c.userId = @userId AND c.promptType = @promptType AND c.isCurrent = true"
            result = list(self.prompt_container.query_items(
                query=query,
                parameters=[
                    {"name": "@userId", "value": user_id},
                    {"name": "@promptType", "value": prompt_type}
                ],
                enable_cross_partition_query=True
            ))
            if result:
                result[0]["prompt_name"] = result[0].pop("promptName")
                result[0]["prompt_type"] = result[0].pop("promptType")
                result[0]["prompt_value"] = result[0].pop("promptValue")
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
        
    def store_sharepoint_state(self, source_url: str, state: str):
        """Store SharePoint state in Cosmos DB."""
        try:
            existing_state = self.get_sharepoint_state(source_url)
            sharepoint_state = {
                "id": existing_state["id"] if existing_state else str(uuid4()),
                "source_url": source_url,
                "state": state,
                "created_at": get_timestring(get_current_datetime_utc()),
            }
            self.sharepoint_container_instance().upsert_item(sharepoint_state)
            return sharepoint_state
        except CosmosHttpResponseError as err:
            raise Exception(f"Error storing SharePoint state: {err}")
        
    def get_all_sharepoint_states(self):
        """Fetch all SharePoint states from Cosmos DB."""
        try:
            query = "SELECT * FROM c"
            items = list(self.sharepoint_container_instance().query_items(query=query, enable_cross_partition_query=True))
            return items
        except CosmosHttpResponseError as err:
            raise Exception(f"Error fetching SharePoint states: {err}")
        
    def get_sharepoint_state(self, source_url: str):
        """Fetch SharePoint state by source URL from Cosmos DB."""
        try:
            query = f"SELECT * FROM c WHERE c.source_url = @sourceUrl"
            parameters = [{"name": "@sourceUrl", "value": source_url}]
            items = list(self.sharepoint_container_instance().query_items(query=query, parameters=parameters, enable_cross_partition_query=True))
            return items[0] if items else None
        except CosmosHttpResponseError as err:
            raise Exception(f"Error fetching SharePoint state: {err}")
        
    def delete_sharepoint_state(self, source_url: str):
        """Delete SharePoint state by source URL from Cosmos DB."""
        try:
            existing_state = self.get_sharepoint_state(source_url)
            if existing_state:
                self.sharepoint_container_instance().delete_item(item=existing_state["id"], partition_key=source_url)
                return True
            return False
        except CosmosHttpResponseError as err:
            raise Exception(f"Error deleting SharePoint state: {err}")
        
    def delete_sharepoint_states(self, source_urls: List[str]):
        """Delete multiple SharePoint states by source URLs from Cosmos DB."""
        try:
            for source_url in source_urls:
                self.delete_sharepoint_state(source_url)
            return True
        except CosmosHttpResponseError as err:
            raise Exception(f"Error deleting SharePoint states: {err}")

    def get_users_by_client_id(self, client_id: str):
        """Fetch all users by client ID from CosmosDB."""
        try:
            query = f"SELECT * FROM c WHERE c.client_id = @client_id"
            parameters = [{"name": "@client_id", "value": client_id}]
            items = list(self.user_container.query_items(query=query, parameters=parameters, enable_cross_partition_query=True))
            return items
        except Exception as err:
            raise err

    def update_client(self, client_id: str, updated_fields: dict):
        """Update a client by its ID with only the provided fields. Also updates/creates associated users by email only."""
        try:
            # Get the existing client document
            existing_item = self.client_container.read_item(item=client_id, partition_key=client_id)
            if not existing_item:
                raise ValueError(f"Client with ID {client_id} not found")

            # Update only the fields that are provided
            for key, value in updated_fields.items():
                cosmos_key = ''.join(word.capitalize() if i > 0 else word for i, word in enumerate(key.split('_')))
                if cosmos_key in ['client_id', 'vector_index_name'] and isinstance(value, str):
                    value = str(uuid.UUID(value))
                if cosmos_key in existing_item:
                    existing_item[cosmos_key] = value

            # Replace the item with updated fields
            updated_item = self.client_container.replace_item(item=existing_item["id"], body=existing_item)

            # --- User sync logic (by email only) ---
            users = updated_fields.get("users", [])
            # Fetch all existing users for this client
            query = f"SELECT * FROM c WHERE c.client_id = @client_id"
            parameters = [{"name": "@client_id", "value": client_id}]
            existing_users = list(self.user_container.query_items(query=query, parameters=parameters, enable_cross_partition_query=True))
            existing_users_by_email = {u.get("email"): u for u in existing_users if u.get("email")}
            payload_emails = set(user["email"] for user in users)

            # Update or create users from payload
            for user in users:
                email = user["email"]
                username = user["username"]
                password = user["password"]
                if not password.startswith("$2b$"):
                    password = hash_password(password)
                if email in existing_users_by_email:
                    # Update existing user
                    old_user = existing_users_by_email[email]
                    user_id = old_user.get("user_id") or str(uuid4())
                    user_item = old_user
                    user_item["username"] = username
                    user_item["password"] = password
                    self.user_container.replace_item(item=user_item["id"], body=user_item)
                else:
                    # Create new user
                    user_item = {
                        "id": str(uuid4()),
                        "user_id": str(uuid4()),
                        "client_id": client_id,
                        "username": username,
                        "email": email,
                        "password": password
                    }
                    self.user_container.create_item(user_item)

            # Delete users not present in the update payload
            for old_user in existing_users:
                old_email = old_user.get("email")
                if old_email not in payload_emails:
                    self.user_container.delete_item(item=old_user["id"], partition_key=old_email)

            return Client(**updated_item)
        except Exception as err:
            raise Exception(f"Error updating client: {err}")