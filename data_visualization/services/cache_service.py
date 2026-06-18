"""
Redis Cache Service for Data Visualization
Implements caching layer to optimize data query performance
"""
import json
import logging
from typing import Any, Optional, Dict
from django.conf import settings
from redis import Redis, ConnectionPool
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

class CacheService:
    """Redis-based caching service for data visualization queries"""
    
    def __init__(self):
        """Initialize Redis connection pool"""
        try:
            self.pool = ConnectionPool(
                host=getattr(settings, 'REDIS_HOST', 'localhost'),
                port=getattr(settings, 'REDIS_PORT', 6379),
                db=getattr(settings, 'REDIS_DB', 0),
                password=getattr(settings, 'REDIS_PASSWORD', None),
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            self.redis_client = Redis(connection_pool=self.pool)
            # Test connection
            self.redis_client.ping()
        except RedisError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None
    
    def get(self, key: str) -> Optional[Any]:
        """
        Retrieve cached data by key
        
        Args:
            key: Cache key string
            
        Returns:
            Cached data or None if not found/expired
        """
        if not self.redis_client:
            return None
            
        try:
            cached_data = self.redis_client.get(key)
            if cached_data:
                return json.loads(cached_data)
        except (RedisError, json.JSONDecodeError) as e:
            logger.warning(f"Cache get failed for key {key}: {e}")
            
        return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> bool:
        """
        Store data in cache with TTL
        
        Args:
            key: Cache key string
            value: Data to cache (must be JSON serializable)
            ttl: Time to live in seconds (default: 1 hour)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.redis_client:
            return False
            
        try:
            serialized_value = json.dumps(value, default=str)
            return self.redis_client.setex(key, ttl, serialized_value)
        except (RedisError, TypeError) as e:
            logger.warning(f"Cache set failed for key {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """
        Delete cached data by key
        
        Args:
            key: Cache key string
            
        Returns:
            True if successful, False otherwise
        """
        if not self.redis_client:
            return False
            
        try:
            return bool(self.redis_client.delete(key))
        except RedisError as e:
            logger.warning(f"Cache delete failed for key {key}: {e}")
            return False
    
    def invalidate_pattern(self, pattern: str) -> int:
        """
        Invalidate all keys matching a pattern
        
        Args:
            pattern: Redis key pattern (e.g., "visualization:*")
            
        Returns:
            Number of keys deleted
        """
        if not self.redis_client:
            return 0
            
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except RedisError as e:
            logger.warning(f"Cache invalidation failed for pattern {pattern}: {e}")
            return 0

# Global cache service instance
cache_service = CacheService()