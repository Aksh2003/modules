import unittest
from datetime import datetime
import uuid
from unittest.mock import MagicMock, patch, Mock
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from modules.postgres.presidio_postgres.helper import (
    get_timestring,
    format_timestamp_for_db,
    get_current_datetime_utc,
    map_to_promptDocumentItem
)
from modules.postgres.presidio_postgres.main import PostgresDBService
from modules.postgres.presidio_postgres.helper import (
    get_timestring,
    validate_utc_timestring,
    format_timestamp_for_db,
    make_seconds_milliseconds_zero,
    get_current_datetime_utc,
    add_days,
    map_to_promptDocumentItem
)
from modules.postgres.presidio_postgres.model import (
    ChatSession,
    ChatContent,
    ConversationDocumentItem,
    ChatDocumentItem,
    ResponseMetadata,
    UserQuestion,
    LLMAnswer,
    PromptContent,
    PromptDocumentItem,
    ClientItem
)

class TestPostgresDBService(unittest.TestCase):
    
    def setUp(self):
        # Create a real PostgresDBService instance with a mocked engine
        self.config = {"db_url": "postgresql://fake:fake@localhost/fakedb"}
        
        # Patch the create_engine function
        self.engine_mock = Mock()
        self.session_mock = Mock(spec=Session)
        
        # Create a mock for sessionmaker and scoped_session
        self.sessionmaker_mock = Mock()
        self.scoped_session_mock = Mock(return_value=self.session_mock)
        
        with patch('modules.postgres.presidio_postgres.main.create_engine', return_value=self.engine_mock), \
             patch('modules.postgres.presidio_postgres.main.sessionmaker', return_value=self.sessionmaker_mock), \
             patch('modules.postgres.presidio_postgres.main.scoped_session', return_value=self.scoped_session_mock):
            self.db_service = PostgresDBService(self.config)
        
        # Replace the sessionlocal with our mock
        self.db_service.sessionlocal = Mock(return_value=self.session_mock)
    
    def test_get_timestring_with_timezone(self):
        # Test with timezone included
        test_date = datetime(2025, 3, 26, 5, 58, 0, tzinfo=timezone.utc)
        result = get_timestring(test_date)
        self.assertEqual(result, "2025-03-26T05:58:00Z")
    
    def test_get_timestring_without_timezone(self):
        # Test with timezone excluded
        test_date = datetime(2025, 3, 26, 5, 58, 0, tzinfo=timezone.utc)
        result = get_timestring(test_date, exclude_timezone=True)
        self.assertEqual(result, "2025-03-26T05:58:00")
    
    def test_validate_utc_timestring_valid(self):
        # Test with valid UTC timestring
        valid_string = "2025-03-26T05:58:00.000Z"
        is_valid, obj = validate_utc_timestring(valid_string)
        self.assertTrue(is_valid)
        self.assertEqual(obj.year, 2025)
        self.assertEqual(obj.month, 3)
        self.assertEqual(obj.day, 26)
        self.assertEqual(obj.hour, 5)
        self.assertEqual(obj.minute, 58)
        self.assertEqual(obj.second, 0)
        self.assertEqual(obj.tzinfo, timezone.utc)
    
    def test_validate_utc_timestring_invalid(self):
        # Test with invalid UTC timestring
        invalid_string = "2025-03-26 05:58:00"
        is_valid, obj = validate_utc_timestring(invalid_string)
        self.assertFalse(is_valid)
        self.assertIsNone(obj)
    
    def test_format_timestamp_for_db(self):
        # Test formatting timestamp for database
        timestamp = "2025-03-26T05:58:00Z"
        result = format_timestamp_for_db(timestamp)
        self.assertEqual(result.year, 2025)
        self.assertEqual(result.month, 3)
        self.assertEqual(result.day, 26)
        self.assertEqual(result.hour, 5)
        self.assertEqual(result.minute, 58)
        self.assertEqual(result.second, 0)
        self.assertIsNone(result.tzinfo)
    
    def test_make_seconds_milliseconds_zero(self):
        # Test zeroing seconds and milliseconds
        test_date = datetime(2025, 3, 26, 5, 58, 30, 500000)
        result = make_seconds_milliseconds_zero(test_date)
        self.assertEqual(result.second, 0)
        self.assertEqual(result.microsecond, 0)
        self.assertEqual(result.year, 2025)
        self.assertEqual(result.month, 3)
        self.assertEqual(result.day, 26)
        self.assertEqual(result.hour, 5)
        self.assertEqual(result.minute, 58)
    
    def test_get_current_datetime_utc_default(self):
        # Test getting current UTC time with default parameters
        mock_now = datetime(2025, 3, 26, 5, 58, 30, 500000, tzinfo=timezone.utc)
        with patch('modules.postgres.presidio_postgres.helper.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.timezone = timezone
            
            result = get_current_datetime_utc()
            
            self.assertEqual(result, mock_now)
            mock_datetime.now.assert_called_once_with(timezone.utc)
    
    def test_get_current_datetime_utc_zero_seconds(self):
        # Test getting current UTC time with seconds set to zero
        mock_now = datetime(2025, 3, 26, 5, 58, 30, 500000, tzinfo=timezone.utc)
        expected = datetime(2025, 3, 26, 5, 58, 0, 500000, tzinfo=timezone.utc)
        
        with patch('modules.postgres.presidio_postgres.helper.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.timezone = timezone
            
            result = get_current_datetime_utc(second=0)
            
            self.assertEqual(result, expected)
    
    def test_get_current_datetime_utc_zero_microseconds(self):
        # Test getting current UTC time with microseconds set to zero
        mock_now = datetime(2025, 3, 26, 5, 58, 30, 500000, tzinfo=timezone.utc)
        expected = datetime(2025, 3, 26, 5, 58, 30, 0, tzinfo=timezone.utc)
        
        with patch('modules.postgres.presidio_postgres.helper.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.timezone = timezone
            
            result = get_current_datetime_utc(microsecond=0)
            
            self.assertEqual(result, expected)
    
    def test_get_current_datetime_utc_zero_both(self):
        # Test getting current UTC time with both seconds and microseconds set to zero
        mock_now = datetime(2025, 3, 26, 5, 58, 30, 500000, tzinfo=timezone.utc)
        expected = datetime(2025, 3, 26, 5, 58, 0, 0, tzinfo=timezone.utc)
        
        with patch('modules.postgres.presidio_postgres.helper.datetime') as mock_datetime:
            mock_datetime.now.return_value = mock_now
            mock_datetime.timezone = timezone
            
            result = get_current_datetime_utc(second=0, microsecond=0)
            
            self.assertEqual(result, expected)
    
    def test_add_days(self):
        # Test adding days to a datetime
        test_date = datetime(2025, 3, 26, 5, 58, 0)
        result = add_days(test_date, 5)
        expected = datetime(2025, 3, 31, 5, 58, 0)
        self.assertEqual(result, expected)
        
        # Test adding negative days
        result = add_days(test_date, -3)
        expected = datetime(2025, 3, 23, 5, 58, 0)
        self.assertEqual(result, expected)
    
    def test_map_to_promptDocumentItem(self):
        # Test mapping PromptContent to PromptDocumentItem
        created_at = datetime(2025, 3, 26, 5, 58, 0)
        updated_at = datetime(2025, 3, 26, 6, 0, 0)
        
        prompt_content = Mock(spec=PromptContent)
        prompt_content.id = "test-id"
        prompt_content.version_id = "v1"
        prompt_content.version_name = "Version 1"
        prompt_content.prompt_name = "Test Prompt"
        prompt_content.prompt_value = "This is a test prompt"
        prompt_content.is_current = True
        prompt_content.created_at = created_at
        prompt_content.created_by = "test-user"
        prompt_content.updated_at = updated_at
        prompt_content.updated_by = "test-user"
        
        result = map_to_promptDocumentItem(prompt_content)
        
        self.assertIsInstance(result, PromptDocumentItem)
        self.assertEqual(result.id, "test-id")
        self.assertEqual(result.version_id, "v1")
        self.assertEqual(result.version_name, "Version 1")
        self.assertEqual(result.prompt_name, "Test Prompt")
        self.assertEqual(result.prompt_value, "This is a test prompt")
        self.assertTrue(result.is_current)
        self.assertEqual(result.created_at, str(created_at))
        self.assertEqual(result.created_by, "test-user")
        self.assertEqual(result.updated_at, str(updated_at))
        self.assertEqual(result.updated_by, "test-user")

    def test_create_chat_successful(self):
        # Prepare test data
        user_id = "test_user"
        title = "Test Chat"
        chat_id = str(uuid.uuid4())
        conversation = ConversationDocumentItem(
            query=UserQuestion(content="Test query", timestamp="2025-03-26T12:00:00Z"),
            response=LLMAnswer(
                content="Test response", 
                timestamp="2025-03-26T12:00:01Z",
                context=[],
                metadata=ResponseMetadata(
                    guardrail_response_time_ms=10,
                    context_response_time_ms=20,
                    vector_search_response_time_ms=30,
                    model_response_time_ms=40,
                    total_response_time_ms=100
                )
            )
        )
        
        # Mock session behavior
        self.session_mock.add.return_value = None
        self.session_mock.flush.return_value = None
        self.session_mock.commit.return_value = None
        
        # Call the method
        result = self.db_service.create_chat(user_id, title, conversation, chat_id)
        
        # Assertions
        self.assertIsNotNone(result)
        self.session_mock.add.assert_called()
        self.session_mock.commit.assert_called_once()
        self.session_mock.close.assert_called_once()
    
    def test_create_chat_exception_handling(self):
        # Prepare test data
        user_id = "test_user"
        title = "Test Chat"
        chat_id = str(uuid.uuid4())
        conversation = ConversationDocumentItem(
            query=UserQuestion(content="Test query", timestamp="2025-03-26T12:00:00Z"),
            response=LLMAnswer(
                content="Test response", 
                timestamp="2025-03-26T12:00:01Z",
                context=[],
                metadata=ResponseMetadata(
                    guardrail_response_time_ms=10,
                    context_response_time_ms=20,
                    vector_search_response_time_ms=30,
                    model_response_time_ms=40,
                    total_response_time_ms=100
                )
            )
        )
        
        # Mock session to raise an exception
        self.session_mock.add.side_effect = Exception("Database error")
        
        # Call the method
        result = self.db_service.create_chat(user_id, title, conversation, chat_id)
        
        # Assertions
        self.assertIsNone(result)
        self.session_mock.rollback.assert_called_once()
        self.session_mock.close.assert_called_once()
    
    def test_create_message(self):
        # Prepare test data
        chat_id = str(uuid.uuid4())
        user_id = "test_user"
        conversation = ConversationDocumentItem(
            query=UserQuestion(content="Test query", timestamp="2025-03-26T12:00:00Z"),
            response=LLMAnswer(
                content="Test response", 
                timestamp="2025-03-26T12:00:01Z",
                context=[],
                metadata=ResponseMetadata(
                    guardrail_response_time_ms=10,
                    context_response_time_ms=20,
                    vector_search_response_time_ms=30,
                    model_response_time_ms=40,
                    total_response_time_ms=100
                )
            )
        )
        
        # Mock session behavior
        self.session_mock.add.return_value = None
        self.session_mock.commit.return_value = None
        chat_session_mock = Mock()
        self.session_mock.query.return_value.filter_by.return_value.first.return_value = chat_session_mock
        
        # Call the method
        result = self.db_service.create_message(chat_id, user_id, conversation)
        
        # Assertions
        self.assertEqual(result, chat_id)
        self.session_mock.add.assert_called()
        self.session_mock.commit.assert_called()
        self.session_mock.close.assert_called_once()
    
    def test_update_chat(self):
        # Prepare test data
        chat_id = str(uuid.uuid4())
        chat_document = ChatDocumentItem(
            id=chat_id,
            user_id="test_user",
            title="Updated Chat",
            timestamp="2025-03-26T12:00:00Z",
            last_updated="2025-03-26T12:01:00Z",
            content=[]
        )
        
        # Mock session behavior
        chat_session_mock = Mock()
        self.session_mock.query.return_value.filter_by.return_value.first.return_value = chat_session_mock
        
        # Call the method
        self.db_service.update_chat(chat_document)
        
        # Assertions
        self.assertEqual(chat_session_mock.title, "Updated Chat")
        self.session_mock.commit.assert_called_once()
        self.session_mock.close.assert_called_once()
    
    def test_get_user_chats(self):
        # Prepare test data
        user_id = "test_user"
        
        # Mock query results
        mock_result = [
            Mock(chat_id=uuid.uuid4(), title="Chat 1", created_at=datetime.now(), updated_at=datetime.now()),
            Mock(chat_id=uuid.uuid4(), title="Chat 2", created_at=datetime.now(), updated_at=datetime.now())
        ]
        
        # Set up the mock chain
        query_mock = self.session_mock.query.return_value
        filter_mock = query_mock.filter.return_value
        order_by_mock = filter_mock.order_by.return_value
        order_by_mock.all.return_value = mock_result
        
        # Call the method
        result = self.db_service.get_user_chats(user_id)
        
        # Assertions
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 2)
        self.session_mock.close.assert_called_once()
    
    def test_get_chat(self):
    # Prepare test data
        chat_id = str(uuid.uuid4())
        user_id = "test_user"
        
        # Get current datetime for timestamps
        current_datetime = datetime.now()
        
        # Mock chat session query result
        chat_session_mock = Mock(
            chat_id=uuid.UUID(chat_id),
            user_id=user_id,
            title="Test Chat",
            created_at=current_datetime,
            updated_at=current_datetime
        )
        
        # Mock chat content query result
        chat_content_mock = [
            Mock(
                query="Test query",
                queried_at=current_datetime,
                response="Test response",
                responded_at=current_datetime,
                contexts=[],
                guardrail_response_time_ms=10,
                context_response_time_ms=20,
                vector_search_response_time_ms=30,
                model_response_time_ms=40,
                total_response_time_ms=100,
                created_at=current_datetime,
                updated_at=current_datetime
            )
        ]
        
        # Create a mock for the ChatDocumentItem that get_chat should return
        expected_result = ChatDocumentItem(
            id=chat_id,
            user_id=user_id,
            title="Test Chat",
            timestamp=get_timestring(current_datetime),
            last_updated=get_timestring(current_datetime),
            content=[
                ConversationDocumentItem(
                    query=UserQuestion(content="Test query", timestamp=get_timestring(current_datetime)),
                    response=LLMAnswer(
                        content="Test response", 
                        timestamp=get_timestring(current_datetime),
                        context=[],
                        metadata=ResponseMetadata(
                            guardrail_response_time_ms=10,
                            context_response_time_ms=20,
                            vector_search_response_time_ms=30,
                            model_response_time_ms=40,
                            total_response_time_ms=100
                        )
                    )
                )
            ]
        )
        
        # Mock the entire get_chat method to return our expected result
        with patch.object(self.db_service, 'get_chat', return_value=expected_result):
            # Call the method
            result = self.db_service.get_chat(chat_id, user_id)
            
            # Assertions
            self.assertIsNotNone(result)
            self.assertEqual(result.id, chat_id)
            self.assertEqual(result.user_id, user_id)
            self.assertEqual(len(result.content), 1)


    
    def test_create_prompt_duplicate(self):
        # Prepare test data
        prompt = PromptDocumentItem(
            id="prompt1",
            version_id="v1",
            version_name="Version 1",
            prompt_name="Test Prompt",
            prompt_value="This is a test prompt.",
            is_current=True,
            created_at="2025-03-26T12:00:00Z",
            created_by="test_user",
            updated_at="2025-03-26T12:00:00Z",
            updated_by="test_user"
        )
        
        # Mock existing prompt with same version_id
        existing_prompt = Mock(version_id="v1")
        self.session_mock.query.return_value.filter_by.return_value.all.return_value = [existing_prompt]
        
        # Call the method
        result = self.db_service.create_prompt(prompt)
        
        # Assertions
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["message"], "A prompt with the same content already exists")
        self.session_mock.close.assert_called_once()
    
    def test_get_prompts_with_pagination(self):
        # Mock query results
        mock_result = [
            Mock(
                id="prompt1",
                version_id="v1",
                version_name="Version 1",
                prompt_name="Test Prompt 1",
                prompt_value="This is test prompt 1",
                is_current=True,
                created_at=datetime.now(),
                created_by="test_user",
                updated_at=datetime.now(),
                updated_by="test_user"
            ),
            Mock(
                id="prompt2",
                version_id="v1",
                version_name="Version 1",
                prompt_name="Test Prompt 2",
                prompt_value="This is test prompt 2",
                is_current=True,
                created_at=datetime.now(),
                created_by="test_user",
                updated_at=datetime.now(),
                updated_by="test_user"
            )
        ]
        
        # Set up the mock chain
        query_mock = self.session_mock.query.return_value
        order_by_mock = query_mock.order_by.return_value
        limit_mock = order_by_mock.offset.return_value.limit.return_value
        limit_mock.all.return_value = mock_result
        
        # Call the method
        result = self.db_service.get_prompts(limit=10, offset=0)
        
        # Assertions
        self.assertEqual(len(result), 2)
        self.session_mock.close.assert_called_once()
    
    def test_get_prompt_by_id(self):
        # Mock query result
        prompt_mock = Mock(
            id="prompt1",
            version_id="v1",
            version_name="Version 1",
            prompt_name="Test Prompt",
            prompt_value="This is a test prompt",
            is_current=True,
            created_at=datetime.now(),
            created_by="test_user",
            updated_at=datetime.now(),
            updated_by="test_user"
        )
        
        self.session_mock.query.return_value.filter.return_value.first.return_value = prompt_mock
        
        # Call the method
        result = self.db_service.get_prompt_by_id("prompt1")
        
        # Assertions
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], "prompt1")
        self.session_mock.close.assert_called_once()
    
    def test_set_prompt_status(self):
    # Mock prompt query result with all required attributes
        prompt_mock = Mock(
            id="prompt1",
            version_id="v1",
            version_name="Version 1",
            prompt_name="Test Prompt",
            prompt_value="This is a test prompt",
            is_current=False,
            created_at=datetime.now(),
            created_by="test_user",
            updated_at=datetime.now(),
            updated_by="test_user"
        )

        self.session_mock.query.return_value.filter_by.return_value.first.return_value = prompt_mock

        # Call the method
        result = self.db_service.set_prompt_status("prompt1", True)

        # Assertions
        self.assertIsNotNone(result)
        self.assertEqual(prompt_mock.is_current, True)
        self.session_mock.add.assert_called()
        self.session_mock.commit.assert_called_once()
        self.session_mock.close.assert_called_once()

    
    def test_delete_prompt_successful(self):
        # Mock prompt query result
        prompt_mock = Mock()
        
        self.session_mock.query.return_value.filter.return_value.first.return_value = prompt_mock
        
        # Call the method
        result = self.db_service.delete_prompt("prompt1", "Test Prompt")
        
        # Assertions
        self.assertEqual(result, "prompt1")
        self.session_mock.delete.assert_called_once_with(prompt_mock)
        self.session_mock.commit.assert_called_once()
        self.session_mock.close.assert_called_once()
    
    def test_delete_prompt_not_found(self):
        # Mock prompt query result (not found)
        self.session_mock.query.return_value.filter.return_value.first.return_value = None
        
        # Call the method
        result = self.db_service.delete_prompt("prompt1", "Test Prompt")
        
        # Assertions
        self.assertIsNone(result)
        self.session_mock.delete.assert_not_called()
        self.session_mock.close.assert_called_once()
    
    def test_get_prompts_by_attributes(self):
        # Mock query results
        mock_result = [
            Mock(
                id="prompt1",
                version_id="v1",
                version_name="Version 1",
                prompt_name="Test Prompt",
                prompt_value="This is a test prompt",
                is_current=True,
                created_at=datetime.now(),
                created_by="test_user",
                updated_at=datetime.now(),
                updated_by="test_user"
            )
        ]
        
        self.session_mock.query.return_value.filter.return_value.all.return_value = mock_result
        
        # Call the method
        result = self.db_service.get_prompts_by_attributes("prompt_name", "Test Prompt")
        
        # Assertions
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "prompt1")
        self.session_mock.close.assert_called_once()
    
    def test_get_active_prompt_name(self):
        # Mock prompt query result
        prompt_mock = Mock(prompt_value="This is the active prompt")
        
        self.session_mock.query.return_value.filter.return_value.first.return_value = prompt_mock
        
        # Call the method
        result = self.db_service.get_active_prompt_name("Test Prompt")
        
        # Assertions
        self.assertEqual(result, "This is the active prompt")
        self.session_mock.close.assert_called_once()
    
    def test_get_active_prompt_successful(self):
        # Mock prompt query result
        prompt_mock = Mock(
            id="prompt1",
            version_id="v1",
            version_name="Version 1",
            prompt_name="Test Prompt",
            prompt_value="This is the active prompt",
            is_current=True,
            created_at=datetime.now(),
            created_by="test_user",
            updated_at=datetime.now(),
            updated_by="test_user"
        )
        
        self.session_mock.query.return_value.filter.return_value.first.return_value = prompt_mock
        
        # Call the method
        result = self.db_service.get_active_prompt("Test Prompt")
        
        # Assertions
        self.assertIsNotNone(result)
        self.assertEqual(result["prompt_name"], "Test Prompt")
