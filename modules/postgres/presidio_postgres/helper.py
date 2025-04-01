from typing import List
from .model import PromptDocumentItem, PromptContent
from datetime import datetime, timezone, timedelta
from passlib.hash import bcrypt

def hash_password(password):
    return bcrypt.hash(password)
def get_timestring(datetime_obj: datetime, exclude_timezone: bool = False) -> str:
    if exclude_timezone:
        return datetime_obj.strftime("%Y-%m-%dT%H:%M:%S")
    else:
        return datetime_obj.strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_utc_timestring(utc_string: str):
    try:
        obj = datetime.strptime(utc_string, '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=timezone.utc)
        return True, obj
    except ValueError:
        return False, None


def format_timestamp_for_db(timestamp: str) -> datetime:
    obj = datetime.strptime(timestamp, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=None)
    return obj


def make_seconds_milliseconds_zero(datetime_obj: datetime) -> datetime:
    return datetime_obj.replace(second=0, microsecond=0)


def get_current_datetime_utc(second = None, microsecond = None) -> datetime:
    utc = datetime.now(timezone.utc)
    if not second == None:
        utc = utc.replace(second=0)
    if not microsecond == None:
        utc = utc.replace(microsecond=0)
    return utc


def add_days(datetime_obj: datetime, days_to_add: int) -> datetime:
    return datetime_obj + timedelta(days=days_to_add)

def map_to_promptDocumentItem(item: PromptContent) -> PromptDocumentItem:
    return PromptDocumentItem(
        id=str(item.id),
        version_id=item.version_id,
        user_id = str(item.user_id),
        version_name = str(item.version_name),
        prompt_name=item.prompt_name,
        prompt_type=item.prompt_type,
        prompt_value=item.prompt_value,
        is_current=item.is_current,
        created_at=str(item.created_at),
        created_by=item.created_by,
        updated_at=str(item.updated_at),
        updated_by=item.updated_by
    )
