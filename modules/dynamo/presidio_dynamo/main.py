import boto3
from boto3.dynamodb.conditions import Key, Attr
from datetime import datetime
import uuid
from typing import List
from .model import ClientItem, PromptDocumentItem, ConversationDocumentItem, Users, ChatDocumentItem, UserItem, Appearance
from .helper import convert_floats_to_decimal, get_current_datetime_utc, get_timestring, hash_password

class DynamoDBService:
    """Service to handle chat history operations in PostgreSQL."""

    def __init__(self, config):
        """Initialize DynamoDB connection."""
        dynamodb = boto3.resource('dynamodb')
        self.chat_table = dynamodb.Table(config['chat_table'])
        self.prompt_table = dynamodb.Table(config['prompt_table'])
        self.user_client_table = dynamodb.Table(config['user_client_table'])
        self.quick_links_table = dynamodb.Table(config['quick_links_table'])
        print("DynamoDBService initialized successfully.")

    def create_chat(self, user_id: str, title: str, conversation: ConversationDocumentItem, chat_id: str = None):
        try:
            current_timestamp = datetime.fromisoformat(get_timestring(get_current_datetime_utc(), exclude_timezone=True))
            
            chat_id = chat_id if chat_id else str(uuid.uuid4())
        
            chat_document = {
                'chat_id': chat_id,
                'user_id': user_id,
                'title': title,
                'created_at': str(current_timestamp),
                'updated_at': str(current_timestamp),
                'content': [conversation.model_dump(by_alias=True)]  
            }
            chat_document = convert_floats_to_decimal(chat_document)
            self.chat_table.put_item(Item=chat_document)
            return chat_id
        except Exception as e:
            raise e

    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        try:
            response = self.chat_table.get_item(Key={'chat_id': chat_id, 'user_id': user_id})
        
            if 'Item' not in response:
                raise ValueError("Chat not found")
            
            chat_document = response['Item']
            
            # Append the new conversation to the content list
            chat_document['content'].append(conversation.model_dump(by_alias=True))
            chat_document['updated_at'] = str(datetime.now())
            chat_document = convert_floats_to_decimal(chat_document)
            self.chat_table.put_item(Item=chat_document)
            return chat_id 
        except Exception as e:
            raise e

    def update_chat(self, chat_document: ChatDocumentItem):
        try:
            timestamp = datetime.utcnow().isoformat()

            self.chat_table.update_item(
                Key={"user_id": chat_document.user_id, "chat_id": chat_document.id},
                UpdateExpression="SET title = :title, updated_at = :updated_at",
                ExpressionAttributeValues={":title": chat_document.title, ":updated_at": timestamp}
            )

        except Exception as e:
            raise e

    def get_user_chats(self, user_id: str, limit: int = None, offset: int = None):
        try:
            response = self.chat_table.query(
                KeyConditionExpression=Key("user_id").eq(user_id),
                ProjectionExpression="chat_id, title, created_at, updated_at"
            )
            chats = [
                {
                    "id": item["chat_id"],
                    "title": item["title"],
                    "timestamp": item["created_at"],
                    "last_updated": item["updated_at"]
                }
                for item in response.get("Items", [])
            ]

            return chats

        except Exception as e:
            raise e
    
    def get_chat(self, chat_id: str, user_id: str) -> ChatDocumentItem:
        try:
            response = self.chat_table.get_item(Key={"user_id": user_id, "chat_id": chat_id})
            chat_item = response.get("Item")

            if not chat_item:
                return None

            return ChatDocumentItem(
                    id = chat_id,
                    user_id = user_id,
                    title = chat_item["title"],
                    timestamp = chat_item["created_at"],
                    last_updated = chat_item["updated_at"],
                    content = chat_item["content"]
                )
        except Exception as e:
            raise e
   
    
    def create_prompt(self, prompt: PromptDocumentItem):
        """Create a new prompt in PostgreSQL."""
        try:
            prompt_dict = prompt.model_dump()
            prompt_name = prompt_dict["prompt_name"]
            version_id = prompt_dict["version_id"]

            # Check if a prompt with the same name and version already exists
            existing_prompts = self.prompt_table.query(
                KeyConditionExpression="prompt_name = :name",
                ExpressionAttributeValues={":name": prompt_name}
            )["Items"]
            
            if any(existing_prompt["version_id"] == version_id for existing_prompt in existing_prompts):
                return {"status": "failed", "message": "A prompt with the same content already exists"}

            # Find and deactivate the currently active prompt
            active_prompts = [p for p in existing_prompts if p.get("is_current", False)]
            
            for active_prompt in active_prompts:
                self.prompt_table.update_item(
                    Key={"prompt_name": prompt_name, "id": active_prompt["id"]},
                    UpdateExpression="SET is_current = :false",
                    ExpressionAttributeValues={":false": False}
                )

            # Insert the new prompt
            self.prompt_table.put_item(Item=prompt_dict)

            return {"status": "success", "data": prompt_dict, "message": "Prompt created successfully"}
        except Exception as err:
            return {"status": "failed", "message": "Database error occurred"}
    
    def get_prompts(self, user_id:str, limit: int = None, offset: int = 0):
        """Fetch prompts with pagination."""
        try:
            scan_kwargs = {
                "FilterExpression": "user_id = :user_id",
                "ExpressionAttributeValues": {":user_id": user_id},
            }
            
            response = self.prompt_table.scan(**scan_kwargs)
            prompts = response.get("Items", [])
            
            return prompts
        except Exception as err:
            raise err

    def get_prompt_by_id(self, prompt_id: str):
        """Fetch a prompt by ID."""
        try:
            response = self.prompt_table.scan(
                FilterExpression="id = :id",
                ExpressionAttributeValues={":id": prompt_id}
            )
            items = response.get("Items", [])
            return items[0] if items else None
                
        except Exception as err:
            raise err

    def set_prompt_status(self, prompt_id: str, is_current: bool):
        """Update prompt status."""
        try:
            # Retrieve the prompt by ID
            prompt = self.get_prompt_by_id(prompt_id)

            if not prompt:
                return None

            prompt_name = prompt["prompt_name"]

            # If setting as current, deactivate the existing active prompts with the same type
            if is_current:
                active_prompts = self.prompt_table.scan(
                    FilterExpression="prompt_type = :prompt_type AND is_current = :true",
                    ExpressionAttributeValues={
                        ":prompt_type": prompt["prompt_type"],
                        ":true": True
                    }
                )["Items"]

                for active_prompt in active_prompts:
                    self.prompt_table.update_item(
                        Key={"prompt_name": active_prompt["prompt_name"], "id": active_prompt["id"]},
                        UpdateExpression="SET is_current = :false",
                        ExpressionAttributeValues={":false": False}
                    )

            # Update the current prompt's status
            self.prompt_table.update_item(
                Key={"prompt_name": prompt_name, "id": prompt_id},
                UpdateExpression="SET is_current = :current",
                ExpressionAttributeValues={":current": is_current}
            )

            # Return the updated prompt data
            return self.get_prompt_by_id(prompt_id)
        except Exception as err:
            raise err

    def delete_prompt(self, prompt_id: str, prompt_name: str):
        """Delete a prompt."""
        try:
            response = self.prompt_table.delete_item(
                Key={"prompt_name": prompt_name, "id": prompt_id}
            )
            return response

        except Exception as err:
            raise err

    def get_prompts_by_attributes(self, attribute: str, value: str):
        """Fetch prompts based on attributes."""
    
        try:
            attribute = "prompt_name" if attribute == "promptName" else "version_id"
        
            if attribute == "prompt_name":
                response = self.prompt_table.query(
                    KeyConditionExpression="prompt_name = :value",
                    ExpressionAttributeValues={":value": value}
                )
            else:
                response = self.prompt_table.scan(
                    FilterExpression=Attr(attribute).eq(value)
                )
            return response.get("Items", [])
        except Exception as err:
            raise err

    def get_active_prompt_name(self, user_id: str, prompt_type: str):
        try:
            response = self.prompt_table.query(
                KeyConditionExpression="prompt_type = :prompt_type",
                FilterExpression="is_current = :true AND user_id = :user_id",
                ExpressionAttributeValues={
                    ":prompt_type": prompt_type,
                    ":true": True,
                    ":user_id": user_id
                }
            )

            if response["Items"]:
                return response["Items"][0]["prompt_value"]
            
            return {}
        except Exception as err:
            raise err

    def get_active_prompt_for_user(self, prompt_name: str, user_id:str):
        try:
            response = self.prompt_table.query(
                KeyConditionExpression="prompt_name = :name",
                FilterExpression="is_current = :true AND user_id = :user_id",
                ExpressionAttributeValues={
                    ":name": prompt_name,
                    ":true": True,
                    ":user_id": user_id
                }
            )
            prompt = response.get("Items", [])
            return prompt
        except Exception as err:
            raise err

    def get_active_prompt(self, prompt_name: str):
        try:
            response = self.prompt_table.query(
                KeyConditionExpression="prompt_name = :name",
                FilterExpression="is_current = :true",
                ExpressionAttributeValues={
                    ":name": prompt_name,
                    ":true": True
                }
            )

            return response["Items"][0] if response["Items"] else None
        except Exception as err:
            raise err
        
    def get_active_prompts_all_types(self, user_id: str):
        """Fetch active prompts of all types for a given user."""
        try:
            prompt_types = ["chat", "summary", "contextual-query", "guard-rails"]
            active_prompts = []

            for prompt_type in prompt_types:
                response = self.prompt_table.query(
                    KeyConditionExpression="user_id = :user_id AND prompt_type = :prompt_type",
                    FilterExpression="is_current = :true",
                    ExpressionAttributeValues={
                        ":user_id": user_id,
                        ":prompt_type": prompt_type,
                        ":true": True
                    }
                )
                if response.get("Items"):
                    active_prompts.append(response["Items"][0])

            return active_prompts
        except Exception as err:
            raise err
    
    def get_client_by_id(self, client_id: str):
        """Fetch a client by client ID."""
        try:
            response = self.user_client_table.get_item(
                Key={
                    'PK': 'CLIENT', 
                    'SK': client_id  
                }
            )
            if 'Item' in response:
                response = response['Item']
                client = ClientItem(**response)
                return client
            else:
                raise ValueError(f"Client with ID {client_id} not found")
            
        except Exception as err:
            raise err
    
    def get_all_clients(self):
        """Fetch all clients"""
        try:
            response = self.user_client_table.get_item(
                Key={
                    'PK': 'CLIENT'
                }
            )
            if 'Item' in response:
                response = response['Item']
                clients = ClientItem(**response)
                return clients
            else:
                raise ValueError(f"Error while fetching all clients")
            
        except Exception as err:
            raise err
        
    def get_user_by_email(self, user_email: str):
        """Fetch a user by email."""
        try:
            response = self.user_client_table.get_item(
                Key={
                    'PK': 'USER',
                    'SK': user_email
                }
            )
            # Check if the item is found
            if 'Item' in response:
                return UserItem(**response['Item'])
            else:
                raise ValueError(f"User with email {user_email} not found")

        except Exception as err:
            raise err
        
    
    def create_client_user(self, client_id:str, client_name: str, appearance: Appearance, 
                      light_theme_logo: bytes, dark_theme_logo: bytes, 
                      embedding_llm_provider: str, vectordb_type: str, 
                      chat_llm_provider: str, users: List[Users]):
        try:
            client = ClientItem(
                PK = "CLIENT",
                SK = client_id,
                client_id = str(uuid.UUID(client_id)),
                client_name = client_name,
                theme = appearance.theme,
                primary_light_color = appearance.colors.primary_light,
                primary_dark_color = appearance.colors.primary_dark,
                embedding_llm_provider = embedding_llm_provider,
                vectordb_type = vectordb_type,
                chat_llm_provider = chat_llm_provider,
                light_theme_logo = light_theme_logo,  
                dark_theme_logo = dark_theme_logo,
                vector_index_name = str(uuid.UUID(client_id))
            )
            
            client = client.model_dump()
            self.user_client_table.put_item(Item=client)
            
            # Create user records
            for user in users:
                user_id = str(uuid.uuid4())
                db_user = UserItem(
                    PK = "USER",
                    SK = user.email,
                    user_id = str(uuid.UUID(user_id)),
                    client_id = client_id,
                    username = user.username,
                    email = user.email,
                    password = hash_password(user.password)
                )
                user = db_user.model_dump()
                self.user_client_table.put_item(Item=user)
                
            return client["client_id"]
        
        except Exception as err:
            raise err


    def get_quick_links_by_userid(self, userid: str):
        """Fetch all quick links for a given user ID."""
        try:
            response = self.quick_links_table.query(
                KeyConditionExpression="user_id = :user_id",
                ExpressionAttributeValues={":user_id": userid}
            )
            quick_links = []
            for item in response.get('Items', []):
                quick_links.append({
                    "id": item["id"],
                    "userId": item["user_id"],
                    "linkTitle": item["link_title"],
                    "linkDescription": item["link_description"],
                    "prompt": item["prompt"],
                    "createdAt":item['created_at'],
                    "createdBy":item['created_by'],
                })
            return quick_links
        except Exception as err:
            raise err

    def get_quick_link_by_linkid(self, link_id: str, user_id: str):
        """Fetch a quick link by its ID."""

        try:
            response = self.quick_links_table.get_item(
                Key={
                    "user_id": user_id,
                    "id": link_id
                }
            )
            if 'Item' in response:
                item = response['Item']
                return {
                    "id": item["id"],
                    "userId": item["user_id"],
                    "linkTitle": item["link_title"],
                    "linkDescription": item["link_description"],
                    "prompt": item["prompt"],
                    "createdAt":item['created_at'],
                    "createdBy":item['created_by'],
                }
            return None
        except Exception as err:
            raise err

    def update_quick_link(self, link_id: str, user_id: str, data: dict):
        """Update a quick link by its ID."""
        try:
            update_expression = "SET"
            expression_attribute_values = {}

            if "linkTitle" in data:
                update_expression += " link_title = :linkTitle,"
                expression_attribute_values[":linkTitle"] = data["linkTitle"]
            if "linkDescription" in data:
                update_expression += " link_description = :linkDescription,"
                expression_attribute_values[":linkDescription"] = data["linkDescription"]
            if "prompt" in data:
                update_expression += " prompt = :prompt,"
                expression_attribute_values[":prompt"] = data["prompt"]
            if "createdAt" in data:
                update_expression += " created_at = :createdAt,"
                expression_attribute_values[":createdAt"] = data["createdAt"]
            if "createdBy" in data:
                update_expression += " created_by = :createdBy,"
                expression_attribute_values[":createdBy"] = data["createdBy"]

            # Remove trailing comma
            update_expression = update_expression.rstrip(',')
            self.quick_links_table.update_item(
                Key={"user_id": user_id, "id": link_id},
                UpdateExpression=update_expression,
                ExpressionAttributeValues=expression_attribute_values
            )
            return self.get_quick_link_by_linkid(link_id, user_id)
        except Exception as err:
            raise err

    def create_quick_link(self, data: dict):
        """Create a new quick link."""
        try:
            link_id = str(uuid.uuid4()) 
            self.quick_links_table.put_item(
                Item={
                    "id": link_id,
                    "user_id": data["userId"],
                    "link_title": data["linkTitle"],
                    "link_description": data["linkDescription"],
                    "prompt": data["prompt"],
                    "created_at":data['createdAt'],
                    "created_by":data['createdBy'],
                }
            )
            return {
                "id": link_id,
                "userId": data["userId"],
                "linkTitle": data["linkTitle"],
                "linkDescription": data["linkDescription"],
                "prompt": data["prompt"],
                "createdAt":data['createdAt'],
                "createdBy":data['createdBy'],
            }
        except Exception as err:
            raise err