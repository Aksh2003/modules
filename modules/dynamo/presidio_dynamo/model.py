from pydantic import BaseModel, Field, AliasChoices
from typing import Literal, Optional

class ClientItem(BaseModel):
    PK:str
    SK:str
    client_id:str
    client_name:str
    theme:str
    primary_light_color:str
    primary_dark_color : str
    embedding_llm_provider : str
    vectordb_type :str
    chat_llm_provider :str
    light_theme_logo : str
    dark_theme_logo :str
    vector_index_name : str

class UserItem(BaseModel):
    PK:str
    SK:str
    user_id:str
    client_id:str
    email:str
    password:str
    username:str

class Users(BaseModel):
    username: str
    email: str
    password:str

class Colors(BaseModel):
    primary_light: str
    primary_dark: str

class Appearance(BaseModel):
    theme: Literal["slate", "gray", "zinc", "neutral", "stone"]
    colors: Colors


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


class UserChat(BaseModel):
    id: str
    title: str
    timestamp: str
    last_updated: str = Field(validation_alias=AliasChoices("last_updated", "lastUpdated"), serialization_alias='lastUpdated')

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

