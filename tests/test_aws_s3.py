import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
import boto3
from botocore.exceptions import NoCredentialsError, BotoCoreError, ClientError
from modules.aws_s3.presidio_aws_s3.main import _connect, _list_objects, _download_object, retrieve_files

# Original working tests
def test_connect():
    with patch('boto3.Session') as mock_session:
        mock_credentials = MagicMock()
        mock_credentials.access_key = 'test_access_key'
        mock_credentials.secret_key = 'test_secret_key'
        mock_credentials.token = 'test_token'
        mock_session.return_value.get_credentials.return_value = mock_credentials

        config = {'access_key_id': 'test_access_key', 'secret_access_key': 'test_secret_key'}
        client = _connect(config)
        assert client is not None

def test_list_objects():
    mock_s3_client = MagicMock()
    mock_s3_client.get_paginator.return_value.paginate.return_value = [
        {'Contents': [{'Key': 'test.pdf'}, {'Key': 'test.docx'}]}
    ]

    objects = _list_objects(mock_s3_client, 'test-bucket')
    assert len(objects) == 2
    assert objects[0]['Key'] == 'test.pdf'

def test_download_object():
    mock_s3_client = MagicMock()
    mock_s3_client.get_object.return_value = {'Body': MagicMock(read=lambda: b'test content')}

    file_name, content = _download_object(mock_s3_client, 'test-bucket', 'test.pdf')
    assert file_name == 'test.pdf'
    assert content == b'test content'

def test_retrieve_files():
    with patch('modules.aws_s3.presidio_aws_s3.main._connect') as mock_connect:
        mock_s3_client = MagicMock()
        mock_connect.return_value = mock_s3_client
        mock_s3_client.get_paginator.return_value.paginate.return_value = [
            {'Contents': [{'Key': 'test.pdf'}]}
        ]
        mock_s3_client.get_object.return_value = {'Body': MagicMock(read=lambda: b'test content')}

        config = {'bucket_name': 'test-bucket'}
        files = retrieve_files(config)
        assert len(files) == 1
        assert files[0].filename == 'test.pdf'

# Additional tests for complete coverage

# Tests for _connect function
def test_connect_with_provided_credentials():
    with patch('boto3.Session') as mock_session:
        mock_session.return_value.get_credentials.return_value = None
        
        config = {
            'access_key_id': 'test_access_key',
            'secret_access_key': 'test_secret_key',
            'session_token': 'test_token'
        }
        
        with patch('boto3.client') as mock_client:
            _connect(config)
            mock_client.assert_called_once_with(
                "s3",
                aws_access_key_id='test_access_key',
                aws_secret_access_key='test_secret_key',
                aws_session_token='test_token'
            )

def test_connect_no_credentials_error():
    with patch('boto3.Session') as mock_session:
        mock_session.side_effect = NoCredentialsError()
        
        config = {'access_key_id': 'test_key', 'secret_access_key': 'test_secret'}
        
        with pytest.raises(HTTPException) as excinfo:
            _connect(config)
        
        assert excinfo.value.status_code == 401
        assert "AWS credentials not found" in excinfo.value.detail

def test_connect_boto_core_error():
    with patch('boto3.Session') as mock_session:
        mock_session.side_effect = BotoCoreError()
        
        config = {'access_key_id': 'test_key', 'secret_access_key': 'test_secret'}
        
        with pytest.raises(HTTPException) as excinfo:
            _connect(config)
        
        assert excinfo.value.status_code == 500
        assert "Error initializing S3 client" in excinfo.value.detail

def test_connect_unexpected_error():
    with patch('boto3.Session') as mock_session:
        mock_session.side_effect = Exception("Unexpected error")
        
        config = {'access_key_id': 'test_key', 'secret_access_key': 'test_secret'}
        
        with pytest.raises(HTTPException) as excinfo:
            _connect(config)
        
        assert excinfo.value.status_code == 500
        assert "Unexpected error" in excinfo.value.detail

# Tests for _list_objects function
def test_list_objects_with_extensions_and_prefix():
    mock_s3_client = MagicMock()
    mock_s3_client.get_paginator.return_value.paginate.return_value = [
        {'Contents': [
            {'Key': 'folder/test.pdf'}, 
            {'Key': 'folder/test.docx'}, 
            {'Key': 'folder/test.exe'}  # Should be filtered out
        ]}
    ]

    objects = _list_objects(mock_s3_client, 'test-bucket', prefix='folder/', extensions=['pdf', 'docx'])
    assert len(objects) == 2
    assert objects[0]['Key'] == 'folder/test.pdf'
    assert objects[1]['Key'] == 'folder/test.docx'

def test_list_objects_empty_response():
    mock_s3_client = MagicMock()
    mock_s3_client.get_paginator.return_value.paginate.return_value = [{}]  # No 'Contents' key

    objects = _list_objects(mock_s3_client, 'test-bucket')
    assert len(objects) == 0

def test_list_objects_no_such_bucket():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': 'NoSuchBucket'}}
    mock_s3_client.get_paginator.return_value.paginate.side_effect = ClientError(error_response, 'list_objects_v2')

    with pytest.raises(HTTPException) as excinfo:
        _list_objects(mock_s3_client, 'non-existent-bucket')
    
    assert excinfo.value.status_code == 404
    assert "Bucket 'non-existent-bucket' not found" in excinfo.value.detail

def test_list_objects_access_denied():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': '403'}}
    mock_s3_client.get_paginator.return_value.paginate.side_effect = ClientError(error_response, 'list_objects_v2')

    with pytest.raises(HTTPException) as excinfo:
        _list_objects(mock_s3_client, 'test-bucket')
    
    assert excinfo.value.status_code == 403
    assert "Access denied" in excinfo.value.detail

def test_list_objects_client_error():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': 'SomeOtherError'}}
    mock_s3_client.get_paginator.return_value.paginate.side_effect = ClientError(error_response, 'list_objects_v2')

    with pytest.raises(HTTPException) as excinfo:
        _list_objects(mock_s3_client, 'test-bucket')
    
    assert excinfo.value.status_code == 500
    assert "S3 client error" in excinfo.value.detail

def test_list_objects_unexpected_error():
    mock_s3_client = MagicMock()
    mock_s3_client.get_paginator.return_value.paginate.side_effect = Exception("Unexpected error")

    with pytest.raises(HTTPException) as excinfo:
        _list_objects(mock_s3_client, 'test-bucket')
    
    assert excinfo.value.status_code == 500
    assert "Unexpected error listing objects" in excinfo.value.detail

# Tests for _download_object function
def test_download_object_no_such_key():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': 'NoSuchKey'}}
    mock_s3_client.get_object.side_effect = ClientError(error_response, 'get_object')

    with pytest.raises(HTTPException) as excinfo:
        _download_object(mock_s3_client, 'test-bucket', 'non-existent-key')
    
    assert excinfo.value.status_code == 404
    assert "Object 'non-existent-key' not found" in excinfo.value.detail

def test_download_object_no_such_bucket():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': 'NoSuchBucket'}}
    mock_s3_client.get_object.side_effect = ClientError(error_response, 'get_object')

    with pytest.raises(HTTPException) as excinfo:
        _download_object(mock_s3_client, 'non-existent-bucket', 'test.pdf')
    
    assert excinfo.value.status_code == 404
    assert "Bucket 'non-existent-bucket' not found" in excinfo.value.detail

def test_download_object_client_error():
    mock_s3_client = MagicMock()
    error_response = {'Error': {'Code': 'SomeOtherError'}}
    mock_s3_client.get_object.side_effect = ClientError(error_response, 'get_object')

    with pytest.raises(HTTPException) as excinfo:
        _download_object(mock_s3_client, 'test-bucket', 'test.pdf')
    
    assert excinfo.value.status_code == 500
    assert "Error downloading S3 object" in excinfo.value.detail

def test_download_object_unexpected_error():
    mock_s3_client = MagicMock()
    mock_s3_client.get_object.side_effect = Exception("Unexpected error")

    with pytest.raises(HTTPException) as excinfo:
        _download_object(mock_s3_client, 'test-bucket', 'test.pdf')
    
    assert excinfo.value.status_code == 500
    assert "Unexpected error downloading object" in excinfo.value.detail

# Tests for retrieve_files function
def test_retrieve_files_http_exception():
    with patch('modules.aws_s3.presidio_aws_s3.main._connect') as mock_connect:
        mock_connect.side_effect = HTTPException(status_code=401, detail="AWS credentials not found")
        
        config = {'bucket_name': 'test-bucket'}
        
        with pytest.raises(HTTPException) as excinfo:
            retrieve_files(config)
        
        assert excinfo.value.status_code == 401
        assert "AWS credentials not found" in excinfo.value.detail

def test_retrieve_files_unexpected_error():
    with patch('modules.aws_s3.presidio_aws_s3.main._connect') as mock_connect:
        mock_connect.side_effect = Exception("Some unexpected error")
        
        config = {'bucket_name': 'test-bucket'}
        
        with pytest.raises(HTTPException) as excinfo:
            retrieve_files(config)
        
        assert excinfo.value.status_code == 500
        assert "Unexpected error" in excinfo.value.detail
