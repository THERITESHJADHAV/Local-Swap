"""
MongoDB connection helper.
Provides a single shared connection to the MongoDB database.
"""
from pymongo import MongoClient
from django.conf import settings

# Create client once (connection pooling handled by PyMongo)
_client = None
_db = None


def get_db():
    """Get the MongoDB database instance."""
    global _client, _db
    if _db is None:
        _client = MongoClient(settings.MONGO_URI)
        _db = _client[settings.MONGO_DB_NAME]
    return _db


def get_collection(name):
    """Get a MongoDB collection by name."""
    return get_db()[name]
