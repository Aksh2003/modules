import json
import re
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy import create_engine, desc, asc
from datetime import datetime
import uuid
from typing import List
from .model import PromptContent, PromptDocumentItem, ChatContent, ChatSession, ConversationDocumentItem, UserChat, ChatDocumentItem, ResponseMetadata, UserQuestion, LLMAnswer, QuickLinks, User, Appearance, Users, Client, Sharepoint
from .helper import map_to_promptDocumentItem, get_current_datetime_utc, get_timestring,get_current_datetime_utc, format_timestamp_for_db, hash_password
class PostgresDBService:
    """Service to handle chat history operations in PostgreSQL."""

    def __init__(self, config):
        """Initialize PostgreSQL connection."""
        print("POSTGRESDB MODULE")
        self.engine = create_engine(config["db_url"], pool_size=10, max_overflow=5)
        self.sessionlocal = scoped_session(sessionmaker(bind=self.engine))
        print("PostgresDBService initialized successfully.")

    def create_chat(self, user_id: str, title: str, conversation: ConversationDocumentItem, chat_id: str = None):
        session = self.sessionlocal()
        try:
            current_timestamp = datetime.fromisoformat(get_timestring(get_current_datetime_utc(), exclude_timezone=True))
            chat_session = ChatSession(
                chat_id=uuid.UUID(chat_id),
                user_id=user_id,
                title=title,
                created_at=current_timestamp,
                updated_at=current_timestamp,
                deleted_at=None
            )

            # Add chat session to the database
            session.add(chat_session)
            session.flush()
            

            # Insert chat contents
            
            chat_content = ChatContent(
                chat_id = chat_session.chat_id,
                query = conversation.query.content,
                queried_at = format_timestamp_for_db(conversation.query.timestamp),
                response = conversation.response.content,
                source_links = json.dumps(conversation.response.sourcelinks),
                responded_at = format_timestamp_for_db(conversation.response.timestamp),
                contexts = conversation.response.context,
                guardrail_response_time_ms = conversation.response.metadata.guardrail_response_time_ms,
                context_response_time_ms = conversation.response.metadata.context_response_time_ms,
                vector_search_response_time_ms = conversation.response.metadata.vector_search_response_time_ms,
                model_response_time_ms = conversation.response.metadata.model_response_time_ms,
                total_response_time_ms = conversation.response.metadata.total_response_time_ms,
                created_at = current_timestamp,
                updated_at = current_timestamp,
                deleted_at = None
            )

            session.add(chat_content)
            session.commit()
            print('chat created')
            return chat_session.chat_id
        except Exception as e:
            session.rollback()
            return None
        finally:
            session.close()

    def create_message(self, chat_id: str, user_id: str, conversation: ConversationDocumentItem):
        session = self.sessionlocal()
        try:
            current_time = get_timestring(get_current_datetime_utc(), exclude_timezone = True)
            chat_content = ChatContent(
                chat_id = chat_id,
                query = conversation.query.content,
                queried_at = format_timestamp_for_db(conversation.query.timestamp),
                response = conversation.response.content,
                source_links = json.dumps(conversation.response.sourcelinks),
                responded_at = format_timestamp_for_db(conversation.response.timestamp),
                contexts = conversation.response.context,
                guardrail_response_time_ms = conversation.response.metadata.guardrail_response_time_ms,
                context_response_time_ms = conversation.response.metadata.context_response_time_ms,
                vector_search_response_time_ms = conversation.response.metadata.vector_search_response_time_ms,
                model_response_time_ms = conversation.response.metadata.model_response_time_ms,
                total_response_time_ms = conversation.response.metadata.total_response_time_ms,
                created_at = datetime.fromisoformat(current_time),
                updated_at = datetime.fromisoformat(current_time),
                deleted_at = None
            )
            session.add(chat_content)
            session.commit()
            chat_session = session.query(ChatSession).filter_by(chat_id=chat_id).first()
            if chat_session:
                chat_session.updated_at = datetime.fromisoformat(current_time)
                session.commit()
            return chat_id 
        except Exception as e:
            session.rollback()
            return None
        finally:
            session.close()

    def update_chat(self, chat_document: ChatDocumentItem):
        session = self.sessionlocal()
        try:
            chat_session = session.query(ChatSession).filter_by(chat_id=chat_document.id).first()

            chat_session.title = chat_document.title  # Update title
            chat_session.updated_at = format_timestamp_for_db(chat_document.last_updated)  # Update timestamp
            session.commit()

        except Exception as e:
            session.rollback()
        finally:
            session.close()

    def get_user_chats(self, user_id: str, limit: int = None, offset: int = None):
        session = self.sessionlocal()
        try:
            query = (
                session.query(ChatSession.chat_id, ChatSession.title, ChatSession.created_at, ChatSession.updated_at)
                .filter((ChatSession.user_id == user_id) & (ChatSession.deleted_at == None))
                .order_by(desc(ChatSession.updated_at))
            )

            if limit:
                query = query.offset(offset).limit(limit)

            result = query.all()
            chats = []
            for item in result:
                chat = UserChat(
                    id = str(item.chat_id),
                    title = item.title,
                    timestamp = get_timestring(item.created_at),
                    last_updated = get_timestring(item.updated_at)
                )
                chats.append(chat.model_dump())
            return chats

        except Exception as e:
            return None
        finally:
            session.close()
    
    def get_chat(self, chat_id: str, user_id: str) -> ChatDocumentItem:
        session = self.sessionlocal()
        try:
            chat_session_query = session.query(
                    ChatSession.chat_id, 
                    ChatSession.user_id, 
                    ChatSession.title, 
                    ChatSession.created_at, 
                    ChatSession.updated_at
                ).filter(( ChatSession.chat_id == uuid.UUID(chat_id) ) & ( ChatSession.user_id == user_id ) & ( ChatSession.deleted_at == None ) )

            chat_session = chat_session_query.all()
            if len(chat_session) == 0:
                return None
            chat_session = chat_session[0]
            
            chat_content_query = session.query(
                    ChatContent.query, 
                    ChatContent.queried_at, 
                    ChatContent.response, 
                    ChatContent.source_links,
                    ChatContent.responded_at, 
                    ChatContent.contexts, 
                    ChatContent.guardrail_response_time_ms, 
                    ChatContent.context_response_time_ms,
                    ChatContent.vector_search_response_time_ms,
                    ChatContent.model_response_time_ms, 
                    ChatContent.total_response_time_ms, 
                    ChatContent.created_at, 
                    ChatContent.updated_at
                ).filter( 
                    ( ChatContent.chat_id == uuid.UUID(chat_id) ) & 
                    ( ChatContent.deleted_at == None ) 
                ).order_by(asc(ChatContent.id))
                
            chat_content = chat_content_query.all()
            content: List[ConversationDocumentItem] = []
            for item in chat_content:
                document_item = ConversationDocumentItem(
                    query = UserQuestion(
                        content=item.query,
                        timestamp= get_timestring(item.queried_at)
                    ),
                    response = LLMAnswer(
                        content=item.response,
                        timestamp= get_timestring(item.responded_at),
                        context = item.contexts,
                        metadata=ResponseMetadata(
                            guardrail_response_time_ms = item.guardrail_response_time_ms,
                            context_response_time_ms = item.context_response_time_ms,
                            vector_search_response_time_ms = item.vector_search_response_time_ms,
                            model_response_time_ms = item.model_response_time_ms,
                            total_response_time_ms = item.total_response_time_ms,
                            sources=json.loads(item.source_links)["sources"] if item.source_links else None
                        )
                    )
                )
                content.append(document_item)
            chat_document_item = ChatDocumentItem(
                id = chat_id,
                user_id = user_id,
                title = chat_session.title,
                timestamp = get_timestring(chat_session.created_at),
                last_updated = get_timestring(chat_session.updated_at),
                content = content
            )
            return chat_document_item
        except Exception as e:
            return None
        finally:
            session.close()
   
    
    def create_prompt(self, prompt: PromptDocumentItem):
        """Create a new prompt in PostgreSQL."""
        session = self.sessionlocal()
        try:

            # Check if a prompt with the same name and content already exists
            existing_prompts = session.query(PromptContent).filter_by(prompt_name=prompt.prompt_name).all()
            if existing_prompts:
                if any(existing_prompt.version_id == prompt.version_id for existing_prompt in existing_prompts):
                    return {"status": "failed", "message": "A prompt with the same content already exists"}   

            # Insert the new prompt
            prompt_payload = PromptContent(
                id=prompt.id,
                version_id=prompt.version_id,
                user_id=prompt.user_id,
                version_name = prompt.version_name,
                prompt_name=prompt.prompt_name,
                prompt_type=prompt.prompt_type,
                prompt_value=prompt.prompt_value,
                is_current=prompt.is_current,
                created_at=prompt.created_at,
                created_by=prompt.created_by,
                updated_at=prompt.updated_at,
                updated_by=prompt.updated_by,
            )
            session.add(prompt_payload)
            session.commit()

            promptData = map_to_promptDocumentItem(prompt_payload)

            return {"status": "success", "data": promptData.model_dump() , "message": "Prompt created successfully"}
        
        except Exception as err:
            session.rollback()
            return {"status": "failed", "message": "Database error occurred"}
        
        finally:
            session.close()

    def get_prompts(self, user_id: str, limit: int = None, offset: int = 0):
        """Fetch prompts with pagination and filter by user_id."""
        session = self.sessionlocal()
        try:
            query = (
                session.query(PromptContent)
                .filter(PromptContent.user_id == user_id)
                .order_by(PromptContent.updated_at.desc())
            )
            if limit:
                query = query.offset(offset).limit(limit)
            result = query.all()
            prompts = [map_to_promptDocumentItem(item).model_dump() for item in result]
            return prompts
        except Exception as err:
            raise err
        finally:
            session.close()

    def get_prompt_by_id(self, user_id:str, prompt_id: str):
        """Fetch a prompt by ID."""
        session = self.sessionlocal()
        try:
            result = session.query(PromptContent).filter(PromptContent.id == prompt_id).first()
            return map_to_promptDocumentItem(result).model_dump() if result else None
            
        except Exception as err:
            raise err
        finally:
            session.close()

    def set_prompt_status(self, user_id:str, prompt_id: str, is_current: bool):
        """Update prompt status."""

        session = self.sessionlocal()
        try:

            # Retrieve the prompt by ID
            prompt_session = session.query(PromptContent).filter_by(id=prompt_id).first()

            if not prompt_session:
                return None

            # If setting as current, deactivate the existing active prompt with the same name
            if is_current:
                # Deactivate all other prompts of the same type
                active_prompts = session.query(PromptContent).filter(
                    (PromptContent.prompt_type == prompt_session.prompt_type)
                ).all()
                
                for active_prompt in active_prompts:
                    active_prompt.is_current = False
                    session.add(active_prompt)
            
            # Update the current prompt's status and timestamp
            prompt_session.is_current = is_current
            session.add(prompt_session)
            session.commit()

            
            # Return the updated prompt data
            prompt = map_to_promptDocumentItem(prompt_session)
            return prompt.model_dump()

        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()

    def delete_prompt(self, user_id:str, prompt_id: str, prompt_name: str):
        """Delete a prompt."""
        session = self.sessionlocal()
        try:
            prompt = (
                session.query(PromptContent)
                .filter(PromptContent.id == prompt_id, PromptContent.prompt_name == prompt_name)
                .first()
            )
            if prompt:
                session.delete(prompt)
                session.commit()
                return prompt_id
            else:
                return None

        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()

    def get_prompts_by_attributes(self, user_id:str, attribute: str, value: str):
        """Fetch prompts based on attributes."""

        attribute =  "prompt_name" if attribute=="promptName" else "version_id"
        
        session = self.sessionlocal()
        try:
            query = session.query(PromptContent).filter((getattr(PromptContent, attribute) == value) & (PromptContent.user_id == user_id))
            result = query.all()
            prompts = [map_to_promptDocumentItem(item).model_dump() for item in result]
            return prompts if prompts else None
        except Exception as err:
            raise err
        finally:
            session.close()

    #not used in application
    # def get_active_prompt_name(self, user_id: str, prompt_type: str):
    #     """Fetch active prompt value."""
    #     session = self.sessionlocal()
    #     try:
    #         prompt = (
    #             session.query(PromptContent)
    #             .filter(
    #                 PromptContent.user_id == user_id,
    #                 PromptContent.prompt_type == prompt_type,
    #                 PromptContent.is_current == True
    #             )
    #             .first()
    #         )
    #         return prompt.prompt_value if prompt else {}
    #     except Exception as err:
    #         raise err
    #     finally:
    #         session.close()

    def get_active_prompt_for_user(self, prompt_name: str, user_id:str):

        session = self.sessionlocal()
        try:
            prompt = (
                session.query(PromptContent)
                .filter(
                    PromptContent.prompt_name == prompt_name, 
                    PromptContent.is_current == True, 
                    PromptContent.user_id == user_id
                )
                .first()
            )
            if prompt:
                prompt = map_to_promptDocumentItem(prompt)
                return prompt.model_dump()
            return None
        except Exception as err:
            raise err
        finally:
            session.close()

    #not used in application   
    # def get_active_prompt(self, user_id:str, prompt_name: str):

    #     session = self.sessionlocal()
    #     try:
    #         prompt = (
    #             session.query(PromptContent)
    #             .filter(PromptContent.prompt_name == prompt_name, PromptContent.is_current == True)
    #             .first()
    #         )
    #         if prompt:
    #             prompt = map_to_promptDocumentItem(prompt)
    #             return prompt.model_dump()
    #         return None
    #     except Exception as err:
    #         raise err
    #     finally:
    #         session.close()

    def get_active_prompts_all_types(self, user_id: str):
        """Fetch active prompts for each type for a given user."""
        session = self.sessionlocal()
        try:
            prompt_types = ["chat", "summary", "contextual-query", "guard-rails"]
            active_prompts = []

            for prompt_type in prompt_types:
                prompt = (
                    session.query(PromptContent)
                    .filter(
                        PromptContent.user_id == user_id,
                        PromptContent.prompt_type == prompt_type,
                        PromptContent.is_current == True
                    )
                    .first()
                )
                if prompt:
                    active_prompts.append({
                        "id": str(prompt.id),
                        "user_id": prompt.user_id,
                        "prompt_type": prompt.prompt_type,
                        "prompt_value": prompt.prompt_value,
                        "prompt_name": prompt.prompt_name,
                        "version_id": prompt.version_id,
                        "version_name": prompt.version_name,
                        "is_current": prompt.is_current,
                        "created_at": str(prompt.created_at),
                        "created_by": str(prompt.created_by),
                        "updated_at": str(prompt.updated_at),
                        "updated_by": str(prompt.updated_by)
                    })

            return active_prompts
        except Exception as err:
            raise err
        finally:
            session.close()

    def get_client_by_id(self, client_id: str):
        """Fetch a client by client ID."""
        session = self.sessionlocal()
        try:
            result = session.query(Client).filter(Client.client_id == client_id).first()
            if result:
                return result
            else:
                raise ValueError(f"Client with ID {client_id} not found")
            
        except Exception as err:
            raise err
        finally:
            session.close()
    
    def get_all_clients(self):
        """Fetch all clients"""
        session = self.sessionlocal()
        try:
            clients = session.query(Client).all()
            return clients
        except Exception as err:
            raise err
    
    def get_user_by_email(self, user_email: str):
        """Fetch a user by email."""
        session = self.sessionlocal()
        try:
            user = session.query(User).filter(User.email == user_email).first()
            return user

        except Exception as err:
            raise err
        
        finally:
            session.close()
        
    def create_client_user(self,client_id:str, client_name: str, appearance: Appearance, light_theme_logo: bytes, dark_theme_logo: bytes, embedding_llm_provider: str, vectordb_type: str, chat_llm_provider: str, users: List[Users]):
        session = self.sessionlocal()
        try:
            client = Client(
                        client_id = uuid.UUID(client_id),
                        client_name = client_name,
                        theme = appearance.theme,
                        primary_light_color = appearance.colors.primary_light,
                        primary_dark_color = appearance.colors.primary_dark,
                        embedding_llm_provider = embedding_llm_provider,
                        vectordb_type = vectordb_type,
                        chat_llm_provider = chat_llm_provider,
                        light_theme_logo = light_theme_logo,
                        dark_theme_logo = dark_theme_logo,
                        vector_index_name = uuid.UUID(client_id)
                    )
            session.add(client)
            session.flush()


            for user in users:
                user_id = str(uuid.uuid4()) 
                db_user = User(
                    user_id = uuid.UUID(user_id),
                    client_id = client_id,
                    username = user.username,
                    email = user.email,
                    password = hash_password(user.password)
                )
                session.add(db_user)
                session.flush()
                
            session.commit()
            return client.client_id

        except Exception as err:
            raise err
        finally:
            session.close()

    

    def get_quick_links_by_userid(self, userid: str):
        """Fetch all quick links for a given user ID."""
        session = self.sessionlocal()
        try:
            result = session.query(QuickLinks).filter(QuickLinks.user_id == userid).all()
            quick_links = []
            for link in result:
                quick_links.append({
                    "id": str(link.id),
                    "userId": link.user_id,
                    "linkTitle": link.link_title,
                    "linkDescription": link.link_description,
                    "prompt": link.prompt,
                    "createdAt":str(link.created_at),
                    "createdBy":str(link.created_by),
                })
            return quick_links
        except Exception as err:
            raise err
        finally:
            session.close()

    def get_quick_link_by_linkid(self, link_id: str, user_id:str):
        """Fetch a quick link by its ID."""
        session = self.sessionlocal()
        try:
            result = session.query(QuickLinks).filter(QuickLinks.id == uuid.UUID(link_id) and QuickLinks.user_id== uuid.UUID(user_id)).first()
            if result:
                return {
                    "id": str(result.id),
                    "userId": result.user_id,
                    "linkTitle": result.link_title,
                    "linkDescription": result.link_description,
                    "prompt": result.prompt,
                    "createdAt":str(result.created_at),
                    "createdBy":str(result.created_by),
                }
            return None
        except Exception as err:
            raise err
        finally:
            session.close()

    def update_quick_link(self, link_id: str, data: dict):
        """Update a quick link by its ID."""
        session = self.sessionlocal()
        try:
            quick_link = session.query(QuickLinks).filter(QuickLinks.id == uuid.UUID(link_id)).first()
            if not quick_link:
                return None
            
            if "userId" in data:
                quick_link.user_id = data["userId"]
            if "linkTitle" in data:
                quick_link.link_title = data["linkTitle"]
            if "linkDescription" in data:
                quick_link.link_description = data["linkDescription"]
            if "prompt" in data:
                quick_link.prompt = data["prompt"]
            if "createdAt" in data:
                quick_link.created_at=data["createdAt"]
            if "createdBy" in data:
                quick_link.created_by=data["createdBy"]

            session.commit()
            session.refresh(quick_link)

            return {
                "id": str(quick_link.id),
                "userId": quick_link.user_id,
                "linkTitle": quick_link.link_title,
                "linkDescription": quick_link.link_description,
                "prompt": quick_link.prompt,
                "createdAt":str(quick_link.created_at),
                "createdBy":str(quick_link.created_by),
            }
        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()

    def create_quick_link(self, data: dict):
        """Create a new quick link."""
        session = self.sessionlocal()
        try:
            quick_link = QuickLinks(
                id=uuid.uuid4(),
                user_id=data["userId"],
                link_title=data["linkTitle"],
                link_description=data["linkDescription"],
                prompt=data["prompt"],
                created_at=data["createdAt"],
                created_by=data["createdBy"]
            )
            
            session.add(quick_link)
            session.commit()
            session.refresh(quick_link)

            return {
                "id": str(quick_link.id),
                "userId": quick_link.user_id,
                "linkTitle": quick_link.link_title,
                "linkDescription": quick_link.link_description,
                "prompt": quick_link.prompt,
                "createdAt":str(quick_link.created_at),
                "createdBy":str(quick_link.created_by),
            }
        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()
    
    def store_sharepoint_state(self, source_url: str, state: str):
        """Store SharePoint state."""
        session = self.sessionlocal()
        try:
            print(f"Storing SharePoint state: {source_url} - {state}")
            state_exists = session.query(Sharepoint).filter(Sharepoint.source_url == source_url).first()

            if state_exists:
                state_exists.state = json.dumps(state)
                session.commit()
                print(f"Updated SharePoint state for {source_url}")
            else:
                sharepoint_state = Sharepoint(
                    source_url=source_url,
                    state=json.dumps(state),
                    created_at=datetime.utcnow()
                )
                session.add(sharepoint_state)
                session.commit()
        except Exception as err:
            print(f"Error storing SharePoint state: {err}")
            session.rollback()
            raise err
        finally:
            session.close()

    def get_all_sharepoint_states(self):
        """Fetch all SharePoint states."""
        print("Fetching all SharePoint states")
        session = self.sessionlocal()
        try:
            states = session.query(Sharepoint).all()
            return [{
                "source_url": state.source_url,
                "state": json.loads(state.state),
            } for state in states]
        except Exception as err:
            print(f"Error fetching SharePoint states: {err}")
            raise err
        finally:
            session.close()

    def get_sharepoint_state(self, source_url: str):
        """Fetch SharePoint state by URL."""
        session = self.sessionlocal()
        try:
            state = session.query(Sharepoint).filter(Sharepoint.source_url == source_url).first()
            return state
        except Exception as err:
            raise err
        finally:
            session.close()

    def delete_sharepoint_state(self, source_url: str):
        """Delete SharePoint state by URL."""
        session = self.sessionlocal()
        try:
            state = session.query(Sharepoint).filter(Sharepoint.source_url == source_url).first()
            if state:
                session.delete(state)
                session.commit()
                return True
            return False
        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()

    def delete_sharepoint_states(self, source_urls: List[str]):
        """Delete SharePoint states by URLs."""
        session = self.sessionlocal()
        try:
            for source_url in source_urls:
                state = session.query(Sharepoint).filter(Sharepoint.source_url == source_url).first()
                if state:
                    session.delete(state)
            session.commit()
            return True
        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()

    def get_users_by_client_id(self, client_id: str):
        """Fetch all users by client ID."""
        session = self.sessionlocal()
        try:
            users = session.query(User).filter(User.client_id == client_id).all()
            return users
        except Exception as err:
            raise err
        finally:
            session.close()

    def update_client(self, client_id: str, updated_fields: dict):
        """Update a client by its ID with only the provided fields. Also updates/creates associated users by email only."""
        session = self.sessionlocal()
        try:
            client_uuid = uuid.UUID(client_id) if isinstance(client_id, str) else client_id
            # Get client within the session
            client = session.query(Client).filter(Client.client_id == client_uuid).one_or_none()
            if not client:
                raise ValueError(f"Client with ID {client_id} not found")

            # Remove SQLAlchemy internal state
            if '_sa_instance_state' in updated_fields:
                del updated_fields['_sa_instance_state']

            # Update only the fields that exist in the Client model
            for key, value in updated_fields.items():
                if hasattr(Client, key):
                    column = getattr(Client, key, None)
                    if hasattr(column, "property") and hasattr(column.property, "columns"):
                        col_type = column.property.columns[0].type
                        if col_type.__class__.__name__ in ("UUID", "PG_UUID") and isinstance(value, str):
                            value = uuid.UUID(value)
                    setattr(client, key, value)

            
            # --- User sync logic (by email only) ---
            users = updated_fields.get("users", [])
            # Fetch all existing users for this client
            existing_users = session.query(User).filter(User.client_id == client_id).all()
            existing_users_by_email = {u.email: u for u in existing_users if u.email}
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
                    db_user = existing_users_by_email[email]
                    db_user.username = username
                    db_user.password = password
                else:
                    # Create new user
                    user_id = str(uuid.uuid4())
                    db_user = User(
                        user_id=uuid.UUID(user_id),
                        client_id=client_id,
                        username=username,
                        email=email,
                        password=password
                    )
                    session.add(db_user)
            # Delete users not present in the update payload
            for old_user in existing_users:
                if old_user.email not in payload_emails:
                    session.delete(old_user)
            session.commit()
            session.refresh(client)  # Refresh to get updated values
            
            return client
        except Exception as err:
            session.rollback()
            raise err
        finally:
            session.close()


