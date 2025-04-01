from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosResourceNotFoundError, CosmosHttpResponseError
from .model import PromptDocumentItem, ChatDocumentItem, ConversationDocumentItem, UserChat
from .helper import get_current_datetime_utc, get_timestring
from uuid import uuid4

class CosmosDBService:
    """Service to handle chat history operations in CosmosDB."""
    def __init__(self, config):
        print("COSMOSDB MODULE")
        self.client = CosmosClient(config["db_url"], credential=config["auth_key"])
        self.database = self.client.get_database_client(config["client_name"])
        self.container = self.database.get_container_client(config["container_name"])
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

        self.container.upsert_item(body=chat_document.model_dump(by_alias=True))
        return chat_id
    
    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        chat_document = self.get_chat(chat_id, user_id)
        chat_document.content.append(conversation)
        chat_document.last_updated = get_timestring(get_current_datetime_utc())

        self.container.upsert_item(chat_document.model_dump(by_alias=True))
        return chat_id

    def update_chat(self, chat_document: ChatDocumentItem):
        self.container.upsert_item(chat_document.model_dump(by_alias=True))

    def get_user_chats(self, user_id: str, limit: int = None, offset: int = None):
        query_string = f"SELECT c.id, c.title, c.timestamp, c.lastUpdated FROM c WHERE c.userId='{user_id}' ORDER BY c.lastUpdated DESC"
        
        if limit:
            query_string = f"{query_string} OFFSET {offset if offset != None else 0} LIMIT {limit}"
                

        result = self.container.query_items(
            query=query_string,
            enable_cross_partition_query=True
        )
        
        return [UserChat(**item).model_dump() for item in result]

    
    def get_chat(self, chat_id: str, user_id: str) -> ChatDocumentItem:
        try: 
            result = self.container.read_item(item=chat_id, partition_key=user_id)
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
            PromptDocumentItem(**item) for item in self.get_prompts_by_attributes("promptName", prompt.prompt_name)
        ]
            
            if any(existing_prompt.version_id ==  prompt.version_id for existing_prompt in prompts_list_with_current_prompt_name):
                return {"status": "failed", "message": "A prompt with the same content already exists"}
            
            # Deactivate the currently active prompt (if any)
            active_prompt = self.get_active_prompt(prompt.prompt_name)
            if active_prompt:
                active_prompt_id = active_prompt['id']
                self.set_prompt_status(active_prompt_id,False)

            # Insert the new prompt
            self.container.upsert_item(prompt.model_dump(by_alias=True))
            return {"status": "success", "data": prompt, "message": "Prompt created successfully"}
        
        except CosmosHttpResponseError as e:
            return {"status": "failed", "message": "Database error occurred"}

    def get_prompts(self, user_id:str, limit: int = None, offset: int = 0):
        """Fetch prompts with pagination."""
        result = list(self.container.query_items(
        query=f"SELECT * FROM c WHERE c.userId = @userId",
        parameters=[{"name": "@userId", "value": user_id}],
        enable_cross_partition_query=True
        ))
        return [PromptDocumentItem(**item).model_dump() for item in result]

    def get_prompt_by_id(self, prompt_id: str):
        """Fetch a prompt by ID."""
        try:
            query = f"SELECT * FROM c WHERE c.id = @id"
            result = list(self.container.query_items(
               query=query,
               parameters=[{"name": "@id", "value": prompt_id}],
               enable_cross_partition_query=True 
            ))
            if result:
                data =  [PromptDocumentItem(**item) for item in result]
                return data[0].model_dump() if data else None
        except CosmosResourceNotFoundError:
            return None

    def set_prompt_status(self, prompt_id: str, is_current: bool):
        """Update prompt status."""
        #  If setting as current, deactivate the existing active prompt with the same name
        if(is_current):
            current_prompt = self.get_prompt_by_id(prompt_id)
            active_prompt = self.get_active_prompt(current_prompt["prompt_name"])
            self.set_prompt_status(active_prompt['id'],False)

        
        # Update the current prompt's status and timestamp
        query = "SELECT * FROM c WHERE c.id = @id"
        result = list(self.container.query_items(
            query=query,
            parameters=[{"name": "@id", "value": prompt_id}],
            enable_cross_partition_query=True
        ))

        if not result:
            return None  

        prompt_data = result[0]  

        prompt_data["isCurrent"] = is_current
        
        updated_item = self.container.replace_item(item=prompt_data["id"], body=prompt_data)

        return PromptDocumentItem(**updated_item)

    def get_prompts_by_attributes(self, attribute: str, value: str):
        query = f"SELECT * FROM c WHERE c.{attribute} = @value"

        result = self.container.query_items(
            query=query,
            parameters=[{"name": "@value", "value": value}],
            enable_cross_partition_query=True
        )

        return [PromptDocumentItem(**item).model_dump() for item in result]

    def get_active_prompt_name(self, user_id: str, prompt_type:str):
        """Fetch active prompt value."""
        query = f"SELECT * FROM c WHERE c.user_id = @userId AND c.prompt_type = @promptType AND c.isCurrent = true"
        result = list(self.container.query_items(
            query=query,
            parameters=[
            {"name": "@userId", "value": user_id},
            {"name": "@promptType", "value": prompt_type}
            ],
            enable_cross_partition_query=True
        ))
        if(len(result)>0):
            return result[0]['promptValue']
        else:
            return {}
        
    def get_active_prompt(self, promptName: str):
        query = f"SELECT * FROM c WHERE c.promptName = @promptName AND c.isCurrent = true"
        result = list(self.container.query_items(
            query=query,
            parameters=[{"name": "@promptName", "value": promptName}],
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
            result = list(self.container.query_items(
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
        result = list(self.container.query_items(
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
        self.container.delete_item(item=prompt_id, partition_key=prompt_name)
        return prompt_id