from sqlalchemy import (
    Column, String, Text, TIMESTAMP, ForeignKey, ARRAY, REAL, func, Integer, Boolean, LargeBinary
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import uuid
from typing import Optional
from pydantic import BaseModel, Field, AliasChoices
from typing import Literal

Base = declarative_base()

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    chat_id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), nullable=False)
    title = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=func.now())
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now())
    deleted_at = Column(TIMESTAMP, nullable=True)

    # One-to-Many Relationship (ChatSession → ChatContents)
    contents = relationship("ChatContent", back_populates="session", cascade="all, delete-orphan")

class ChatContent(Base):
    __tablename__ = "chat_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(PG_UUID(as_uuid=True), ForeignKey("chat_sessions.chat_id", ondelete="CASCADE"), nullable=False)
    query = Column(Text, nullable=False)
    queried_at = Column(TIMESTAMP, nullable=False)
    response = Column(Text, nullable=False)
    source_links = Column(Text, nullable=True)
    responded_at = Column(TIMESTAMP, nullable=False)
    contexts = Column(ARRAY(Text), nullable=True)
    guardrail_response_time_ms = Column(REAL, nullable=False)
    context_response_time_ms = Column(REAL, nullable=False)
    vector_search_response_time_ms = Column(REAL, nullable=False)
    model_response_time_ms = Column(REAL, nullable=False)
    total_response_time_ms = Column(REAL, nullable=False)
    created_at = Column(TIMESTAMP, default=func.now())
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now())
    deleted_at = Column(TIMESTAMP, nullable=True)

    # Many-to-One Relationship (ChatContent → ChatSession)
    session = relationship("ChatSession", back_populates="contents")


class UserQueryResult(BaseModel):
    query_type: str = Field("whether the query is valid")
    gate: list[str] = Field("the gates which are mentioned in the query")
    terminal: list[str] = Field("the terminals which are mentioned in the query")
    suggested_attributes: list[str] = Field("attributes which were relevant to the query")

# model for representing user query
class UserQuestion(BaseModel):
    content: str
    timestamp: str

class ResponseMetadata(BaseModel):
    guardrail_response_time_ms: float = Field(validation_alias=AliasChoices("guardrail_response_time_ms","guardrailResponseTimeMs"), serialization_alias='guardrailResponseTimeMs', default=0.0)
    context_response_time_ms: float = Field(validation_alias=AliasChoices("context_response_time_ms","contextResponseTimeMs"), serialization_alias='contextResponseTimeMs', default=0.0)
    vector_search_response_time_ms: float = Field(validation_alias=AliasChoices("vector_search_response_time_ms","vectorSearchResponseTimeMs"), serialization_alias='vectorSearchResponseTimeMs', default=0.0)
    model_response_time_ms: float = Field(validation_alias=AliasChoices("model_response_time_ms","modelResponseTimeMs"), serialization_alias='modelResponseTimeMs', default=0.0)
    total_response_time_ms: float = Field(validation_alias=AliasChoices("total_response_time_ms","totalResponseTimeMs"), serialization_alias='totalResponseTimeMs', default=0.0)
    sources: Optional[list] = None

# model for representing generated response from LLM
class LLMAnswer(BaseModel):
    content: str
    timestamp: str
    context: list[str]
    metadata: ResponseMetadata
    sourcelinks: Optional[dict] = None


# model for representing conversation item, which contains user question and response from LLM
class ConversationDocumentItem(BaseModel):
    query: UserQuestion
    response: LLMAnswer

# model representing a chat conversation
class ChatDocumentItem(BaseModel):
    id: str
    user_id: str = Field(validation_alias=AliasChoices("user_id", "userId"), serialization_alias="userId")
    title: str
    timestamp: str
    last_updated: str = Field(validation_alias=AliasChoices("last_updated", "lastUpdated"), serialization_alias='lastUpdated')
    content: list[ConversationDocumentItem]

class Users(BaseModel):
    username: str
    email: str
    password:str

class UserChat(BaseModel):
    id: str
    title: str
    timestamp: str
    last_updated: str = Field(validation_alias=AliasChoices("last_updated", "lastUpdated"), serialization_alias='lastUpdated')

class ChatConversation(UserChat):
    content: list[ConversationDocumentItem]


class PromptContent(Base):
    __tablename__ = "prompt_contents"
 
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_id = Column(String(100), nullable=False)
    user_id = Column(String(100), nullable=False)
    version_name = Column(String(100), nullable=True)
    prompt_name = Column(String(100),nullable=False)
    prompt_type = Column(String(100),nullable=False)
    prompt_value = Column(Text, nullable=False)
    is_current = Column(Boolean, nullable=True)
    created_at = Column(TIMESTAMP, default=func.now())
    created_by = Column(String(100), nullable=True)
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now())
    updated_by = Column(String(100), nullable=True)

class QuickLinks(Base):
    __tablename__ = "quick_links"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), nullable=False)
    link_title = Column(String(100), nullable=False)
    link_description = Column(String(100), nullable=False)
    prompt = Column(Text, nullable=False)
    created_at=Column(TIMESTAMP, default=func.now())
    created_by = Column(String(100), nullable=True)

class Client(Base):
    __tablename__ = "clients"
 
    client_id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_name = Column(String(100), nullable=False)
    theme = Column(String(100), nullable=False)
    primary_light_color = Column(String(100),nullable=False)
    primary_dark_color = Column(String(100), nullable=False)
    embedding_llm_provider = Column(String(100), nullable=False)
    vectordb_type = Column(String(100), nullable=False)
    chat_llm_provider = Column(String(100), nullable=False)
    light_theme_logo = Column(String(100), nullable=False)
    dark_theme_logo = Column(String(100), nullable=False)
    vector_index_name = Column(PG_UUID(as_uuid=True), nullable=False)

    # One-to-Many Relationship (Client → User)
    users = relationship("User", back_populates="client", cascade="all, delete-orphan")

class User(Base):
    __tablename__ = "users"
 
    user_id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id = Column(PG_UUID(as_uuid=True), ForeignKey("clients.client_id", ondelete="CASCADE"), nullable=False)
    username = Column(String(100), nullable=False)
    email = Column(String(120), nullable=False)
    password = Column(String(128), nullable=False)

    # Many-to-One Relationship (User → Client)
    client = relationship("Client", back_populates="users")

# model representing a prompt data
class PromptDocumentItem(BaseModel):    
    id: str
    version_id: str = Field(validation_alias=AliasChoices("version_id", "versionId"), serialization_alias="versionId")
    user_id: str = Field(validation_alias=AliasChoices("user_id", "userId"), serialization_alias="userId")
    version_name: str = Field(validation_alias=AliasChoices("version_name", "versionName"), serialization_alias="versionName")
    prompt_name: str = Field(validation_alias=AliasChoices("prompt_name", "promptName"), serialization_alias="promptName")
    prompt_type: str = Field(validation_alias=AliasChoices("prompt_type", "promptType"), serialization_alias="promptType")
    prompt_value: str = Field(validation_alias=AliasChoices("prompt_value", "promptValue"), serialization_alias="promptValue")
    is_current: bool = Field(validation_alias=AliasChoices("is_current", "isCurrent"), serialization_alias="isCurrent")
    created_at: str = Field(validation_alias=AliasChoices("created_at", "createdAt"), serialization_alias="createdAt")
    created_by: str = Field(validation_alias=AliasChoices("created_by", "createdBy"), serialization_alias="createdBy")
    updated_at: str = Field(validation_alias=AliasChoices("updated_at", "updatedAt"), serialization_alias="updatedAt")
    updated_by: str = Field(validation_alias=AliasChoices("updated_by", "updatedBy"), serialization_alias="updatedBy")

class PromptDocumentResponse(BaseModel):
    data: list[PromptDocumentItem] = Field(default=None)
    message: Optional[str] = Field(default=None)


class Colors(BaseModel):
    primary_light: str
    primary_dark: str

class Appearance(BaseModel):
    theme: Literal["slate", "gray", "zinc", "neutral", "stone"]
    colors: Colors


class QuickLinkItem(BaseModel):    
    id: str
    user_id: str = Field(validation_alias=AliasChoices("user_id", "userId"), serialization_alias="userId")
    link_title: str = Field(validation_alias=AliasChoices("link_title", "linkTitle"), serialization_alias="linkTitle")
    link_description: str = Field(validation_alias=AliasChoices("link_description", "linkDescription"), serialization_alias="linkDescription")
    prompt: str = Field(validation_alias=AliasChoices("prompt", "prompt"), serialization_alias="prompt")
    created_at: str = Field(validation_alias=AliasChoices("created_at", "createdAt"), serialization_alias="createdAt")
    created_by: str = Field(validation_alias=AliasChoices("created_by", "createdBy"), serialization_alias="createdBy")

class Sharepoint(Base):
    __tablename__ = "sharepoint_states"
    # source url is the primary key
    source_url = Column(Text, primary_key=True)
    state = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, default=func.now())
    
class SharepointState(BaseModel):
    source_url: str
    state: str
    created_at: str = Field(validation_alias=AliasChoices("created_at", "createdAt"), serialization_alias="createdAt")