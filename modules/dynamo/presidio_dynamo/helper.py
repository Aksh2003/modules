from decimal import Decimal
from datetime import datetime, timezone
import bcrypt as bcrypt_lib

def hash_password(password: str) -> str:
    """Hash a password using bcrypt with proper length handling."""
    # Truncate password to 72 bytes (bcrypt limitation)
    password_bytes = password.encode('utf-8')[:72]
    
    # Generate salt and hash
    salt = bcrypt_lib.gensalt()
    hashed = bcrypt_lib.hashpw(password_bytes, salt)
    
    return hashed.decode('utf-8')


def get_timestring(datetime_obj: datetime, exclude_timezone: bool = False) -> str:
    if exclude_timezone:
        return datetime_obj.strftime("%Y-%m-%dT%H:%M:%S")
    else:
        return datetime_obj.strftime("%Y-%m-%dT%H:%M:%SZ")

def get_current_datetime_utc(second = None, microsecond = None) -> datetime:
    utc = datetime.now(timezone.utc)
    if not second == None:
        utc = utc.replace(second=0)
    if not microsecond == None:
        utc = utc.replace(microsecond=0)
    return utc

def convert_floats_to_decimal(obj):
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, list):
        return [convert_floats_to_decimal(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: convert_floats_to_decimal(v) for k, v in obj.items()}
    return obj

def transform_model_data(model_data_obj):
    response = model_data_obj.response
    sourcelinks = getattr(response, 'sourcelinks', None)
    if sourcelinks and sourcelinks['sources'] is not None:
        sources = sourcelinks['sources']
        updated_metadata = response.metadata.model_copy(update={"sources": sources})
        updated_response = response.model_copy(update={
            "metadata": updated_metadata,
            "sourcelinks": None
        })
        updated_model_data = model_data_obj.model_copy(update={"response": updated_response})
        return updated_model_data
    return model_data_obj
