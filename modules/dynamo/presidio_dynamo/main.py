import boto3
from boto3.dynamodb.conditions import Key, Attr
from datetime import datetime
import uuid
from typing import List

from pydantic import BaseModel

from data_ingestion.model import FileData
from .model import ClientItem, DataSource, PromptDocumentItem, ConversationDocumentItem, Users, ChatDocumentItem, UserItem, Appearance
from .helper import convert_floats_to_decimal, get_current_datetime_utc, get_timestring, hash_password, transform_model_data

class DynamoDBService:
    """Service to handle chat history operations in PostgreSQL."""

    def __init__(self, config):
        """Initialize DynamoDB connection."""
        self.config = config
        dynamodb = boto3.resource('dynamodb', region_name=config['region'])
        self.chat_table = dynamodb.Table(config['chat_table'])
        self.prompt_table = dynamodb.Table(config['prompt_table'])
        self.user_client_table = dynamodb.Table(config['user_client_table'])
        self.quick_links_table = dynamodb.Table(config['quick_links_table'])

        print("DynamoDBService initialized successfully.")

    def sharepoint_state_table_instance(self):
        if not hasattr(self, 'sharepoint_state_table'):
            dynamodb = boto3.resource('dynamodb', region_name=self.config['region'])
            self.sharepoint_state_table = dynamodb.Table(self.config['sharepoint_state_table'])
        return self.sharepoint_state_table


    def create_chat(self, user_id: str, title: str, conversation: ConversationDocumentItem, chat_id: str = None):
        try:
            current_timestamp = datetime.fromisoformat(get_timestring(get_current_datetime_utc(), exclude_timezone=True))
            content = transform_model_data(conversation)
            
            chat_id = chat_id if chat_id else str(uuid.uuid4())
        
            chat_document = {
                'chat_id': chat_id,
                'user_id': user_id,
                'title': title,
                'created_at': str(current_timestamp),
                'updated_at': str(current_timestamp),
                'content': [content.model_dump(by_alias=True)]  
            }
            chat_document = convert_floats_to_decimal(chat_document)
            self.chat_table.put_item(Item=chat_document)
            return chat_id
        except Exception as e:
            raise e

    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        try:
            response = self.chat_table.get_item(Key={'chat_id': chat_id, 'user_id': user_id})
            content = transform_model_data(conversation)
        
            if 'Item' not in response:
                raise ValueError("Chat not found")
            
            chat_document = response['Item']
            
            # Append the new conversation to the content list
            chat_document['content'].append(content.model_dump(by_alias=True))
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
            user_id = prompt_dict["user_id"]
            version_id = prompt_dict["version_id"]
            prompt_name = prompt_dict["prompt_name"]
            prompt_type = prompt_dict["prompt_type"]

            # Check if a prompt with the same ID exists
            existing_prompt = self.prompt_table.query(
            KeyConditionExpression=Key('user_id').eq(user_id),
            FilterExpression=Attr('prompt_name').eq(prompt_name) & Attr('prompt_type').eq(prompt_type) & Attr('version_id').eq(version_id)
            )

            if existing_prompt['Items']:
                return {"status": "failed", "message": "A prompt with the same content already exists."}
            
            # Find and deactivate the currently active prompt for the user
            active_prompts = self.prompt_table.query(
                KeyConditionExpression=Key("user_id").eq(user_id),
                FilterExpression=Attr("is_current").eq(True)
            )["Items"]
            
            for active_prompt in active_prompts:
                self.prompt_table.update_item(
                    Key={"user_id": user_id, "id": active_prompt["id"]},
                    UpdateExpression="SET is_current = :false",
                    ExpressionAttributeValues={":false": False}
                )

            # Insert the new prompt
            self.prompt_table.put_item(Item=prompt_dict)
            return {"status": "success", "data": prompt_dict, "message": "Prompt created successfully"}
        except Exception as err:
            return {"status": "failed", "message": f"Database error occurred -> {err}"}
    
    def get_prompts(self, user_id:str, limit: int = None, offset: int = 0):
        """Fetch prompts with pagination."""
        try:
            response = self.prompt_table.query(
                KeyConditionExpression=Key("user_id").eq(user_id)
            )
            return response.get("Items", [])
        except Exception as err:
            raise err

    def get_prompt_by_id(self, user_id: str, prompt_id: str):
        """Fetch a prompt by user ID and prompt ID."""
        try:
            response = self.prompt_table.get_item(
                Key={"user_id": user_id, "id": prompt_id}
            )

            # Check if 'Item' exists in the response
            if "Item" in response:
                return response["Item"]
            else:
                return None
        except Exception as err:
            raise err

    def set_prompt_status(self, user_id: str, prompt_id: str, is_current: bool):
        """Update prompt status."""
        try:
            prompt = self.get_prompt_by_id(user_id, prompt_id)
            if not prompt:
                return None

            # If setting as current, deactivate other active prompts for the user
            if is_current:
                active_prompts = self.prompt_table.query(
                    KeyConditionExpression=Key("user_id").eq(user_id),
                    FilterExpression=Attr("is_current").eq(True) & Attr("prompt_type").eq(prompt["prompt_type"])
                )["Items"]
                
                for active_prompt in active_prompts:
                    self.prompt_table.update_item(
                        Key={"user_id": user_id, "id": active_prompt["id"]},
                        UpdateExpression="SET is_current = :false",
                        ExpressionAttributeValues={":false": False}
                    )
            
            # Update the prompt's status
            self.prompt_table.update_item(
                Key={"user_id": user_id, "id": prompt_id},
                UpdateExpression="SET is_current = :current",
                ExpressionAttributeValues={":current": is_current}
            )
            return self.get_prompt_by_id(user_id, prompt_id)
        except Exception as err:
            raise err
        
    def delete_prompt(self, user_id: str, prompt_id: str, prompt_name):
        """Delete a prompt."""
        try:
            self.prompt_table.delete_item(
                Key={"user_id": user_id, "id": prompt_id}
            )
            return {"status": "success", "message": "Prompt deleted successfully"}
        except Exception as err:
            raise err

    def get_prompts_by_attributes(self, user_id: str, attribute: str, value: str):
        """Fetch prompts based on attributes with updated partition and sort keys."""
        try:
            attribute_mapping = {"promptId": "prompt_id", "versionId": "version_id"}
            attribute = attribute_mapping.get(attribute, attribute)

            if attribute == "prompt_id":
                # Fetching a specific prompt under the given user_id
                response = self.prompt_table.get_item(
                    Key={"user_id": user_id, "id": value}
                )
                return [response.get("Item")] if "Item" in response else []
            
            elif attribute == "user_id":
                # Fetching all prompts for a given user_id
                response = self.prompt_table.query(
                    KeyConditionExpression=Key("user_id").eq(user_id)
                )
                return response.get("Items", [])
            
            else:
                # Fetching prompts by filtering based on an attribute
                response = self.prompt_table.scan(
                    FilterExpression=Key("user_id").eq(user_id) & Attr(attribute).eq(value)
                )
                return response.get("Items", [])
        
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
        
    def get_active_prompts_all_types(self, user_id: str):
        """Fetch active prompts of all types for a given user."""
        try:
            prompt_types = ["chat", "summary", "contextual-query", "guard-rails"]
            active_prompts = []

            for prompt_type in prompt_types:
                response = self.prompt_table.query(
                    KeyConditionExpression=Key("user_id").eq(user_id),
                    FilterExpression=Attr("prompt_type").eq(prompt_type) & Attr("is_current").eq(True)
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

    def get_users_by_client_id(self, client_id: str):
        """Fetch all users by client ID."""
        try:
            response = self.user_client_table.query(
                KeyConditionExpression=Key("PK").eq("USER"),
                FilterExpression=Attr("client_id").eq(client_id)
            )
            return response.get("Items", [])
        except Exception as err:
            raise err


    def get_all_clients(self):
        """Fetch all clients"""
        try:
            response = self.user_client_table.query(
                    KeyConditionExpression=Key("PK").eq("CLIENT"),
                )
            clients = []
            if 'Items' in response:
                responses = response['Items']
                for response in responses:
                    clients.append(ClientItem(**response))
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
                      chat_llm_provider: str, users: List[Users], datasources: List[DataSource], file_data: List[FileData]):
        try:
            print('datasources : ', datasources)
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
                vector_index_name = str(uuid.UUID(client_id)),
                datasources = [ds.model_dump() if isinstance(ds, BaseModel) else ds for ds in datasources],
                file_data = [
                    {
                        **fd.model_dump(),
                        "uploadDate": fd.uploadDate.isoformat()
                    } if isinstance(fd, BaseModel) else {
                        **fd,
                        "uploadDate": fd["uploadDate"].isoformat() if isinstance(fd.get("uploadDate"), datetime) else fd["uploadDate"]
                    }
                    for fd in file_data
                ]
            )
            
            print('client : ', client)
            
            client = client.model_dump(mode="json")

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
    
    def store_sharepoint_state(self, source_url: str, state: str):
        # it will upsert the sharepoint state
        # pk is source_url
        """Store the sharepoint state"""
        try:
            print("Storing sharepoint state", source_url, state)
            self.sharepoint_state_table_instance().put_item(
                Item={
                    "source_url": source_url,
                    "state": state,
                    "created_at": str(datetime.utcnow())
                }
            )
            return {
                "source_url": source_url,
                "state": state,
                "created_at": str(datetime.utcnow()),
            }
        except Exception as err:
            raise err
        
    def get_sharepoint_state(self, source_url: str):
        """Get the sharepoint state"""
        try:
            response = self.sharepoint_state_table_instance().get_item(
                Key={
                    "source_url": source_url
                }
            )
            if 'Item' in response:
                item = response['Item']
                return {
                    "source_url": item["source_url"],
                    "state": item["state"],
                    "created_at": item["created_at"],
                }
            return None
        except Exception as err:
            raise err
        
    def get_all_sharepoint_states(self):
        """Get all sharepoint states"""
        try:
            response = self.sharepoint_state_table_instance().scan()
            if 'Items' in response:
                items = response['Items']
                return [
                    {
                        "source_url": item["source_url"],
                        "state": item["state"],
                        "created_at": item["created_at"],
                    }
                    for item in items
                ]
            return []
        except Exception as err:
            raise err
        
    def delete_sharepoint_state(self, source_url: str):
        """Delete the sharepoint state"""
        try:
            self.sharepoint_state_table_instance().delete_item(
                Key={
                    "source_url": source_url
                }
            )
            return {
                "source_url": source_url,
            }
        except Exception as err:
            raise err

    def delete_sharepoint_states(self, source_urls: List[str]):
        """Delete the sharepoint states"""
        try:
            for source_url in source_urls:
                self.sharepoint_state_table_instance().delete_item(
                    Key={
                        "source_url": source_url
                    }
                )
            return {
                "source_urls": source_urls,
            }
        except Exception as err:
            raise err

    def update_client(self, client_id: str, updated_fields: dict):
        """Update a client by its ID with only the provided fields. Also updates/creates associated users by email only."""
        try:
            # Get the existing client
            response = self.user_client_table.get_item(
                Key={
                    'PK': 'CLIENT',
                    'SK': client_id
                }
            )

            if 'Item' not in response:
                raise ValueError(f"Client with ID {client_id} not found")

            update_expression = "SET"
            expression_attribute_values = {}
            expression_attribute_names = {}
            non_user_fields = {k: v for k, v in updated_fields.items() if k != 'users'}

            # Update client fields
            for key, value in non_user_fields.items():
                if key in ['client_id', 'vector_index_name'] and isinstance(value, str):
                    value = str(uuid.UUID(value))
                update_expression += f" #{key} = :{key},"
                expression_attribute_values[f":{key}"] = value
                expression_attribute_names[f"#{key}"] = key

            if expression_attribute_values:
                update_expression = update_expression.rstrip(',')
                self.user_client_table.update_item(
                    Key={'PK': 'CLIENT', 'SK': client_id},
                    UpdateExpression=update_expression,
                    ExpressionAttributeValues=expression_attribute_values,
                    ExpressionAttributeNames=expression_attribute_names
                )

            # --- User sync logic (by email only) ---
            users = updated_fields.get("users", [])
            # Fetch all existing users for this client
            existing_users_resp = self.user_client_table.query(
                KeyConditionExpression=Key("PK").eq("USER"),
                FilterExpression=Attr("client_id").eq(client_id)
            )
            existing_users = existing_users_resp.get("Items", [])
            existing_users_by_email = {u.get("email"): u for u in existing_users if u.get("email")}
            payload_emails = set(user["email"] for user in users)

            # Update or create users from payload
            for user in users:
                email = user["email"]
                username = user["username"]
                password = user["password"]
                # Hash password only if it's a plain-text one
                if not password.startswith("$2b$"):
                    password = hash_password(password)
                if email in existing_users_by_email:
                    # Update existing user
                    old_user = existing_users_by_email[email]
                    user_id = old_user.get("user_id") or str(uuid.uuid4())
                else:
                    # Create new user
                    user_id = str(uuid.uuid4())
                db_user = UserItem(
                    PK="USER",
                    SK=email,
                    user_id=user_id,
                    client_id=client_id,
                    username=username,
                    email=email,
                    password=password
                )
                self.user_client_table.put_item(Item=db_user.model_dump())

            # Delete users not present in the update payload
            for old_user in existing_users:
                old_email = old_user.get("email")
                if old_email not in payload_emails:
                    self.user_client_table.delete_item(Key={"PK": "USER", "SK": old_email})

            # Return updated client
            updated_client = self.user_client_table.get_item(
                Key={'PK': 'CLIENT', 'SK': client_id}
            )['Item']
            return ClientItem(**updated_client)

        except Exception as err:
            raise Exception(f"Error updating client: {err}")
        
