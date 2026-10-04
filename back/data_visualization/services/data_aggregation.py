"""
Data Aggregation Service for handling large datasets efficiently
Implements pagination, streaming, and optimized aggregation logic
"""
import logging
from typing import Dict, Any, Iterator, Optional, List
from django.core.paginator import Paginator
from django.db import models
from django.db.models import QuerySet
from .cache_service import cache_service

logger = logging.getLogger(__name__)

class DataAggregationService:
    """Service for efficient data aggregation and processing"""
    
    def __init__(self, page_size: int = 1000):
        """
        Initialize the service with configurable page size
        
        Args:
            page_size: Number of records to process per page (default: 1000)
        """
        self.page_size = page_size
    
    def get_chart_data(
        self,
        chart_config: Any,
        time_range: str = 'last_7_days',
        filters: Dict[str, Any] = None,
        dimensions: List[str] = None,
        metrics: List[str] = None
    ) -> Dict[str, Any]:
        """
        Get chart data based on chart configuration and parameters
        
        Args:
            chart_config: Chart configuration object
            time_range: Time range for data (e.g., 'last_7_days', 'last_30_days')
            filters: Additional filters to apply
            dimensions: Dimensions to group by
            metrics: Metrics to calculate
            
        Returns:
            Dictionary containing chart data
        """
        # This is a simplified implementation that returns mock data
        # In a real implementation, this would query actual data sources
        return {
            'chart_id': chart_config.id if hasattr(chart_config, 'id') else 1,
            'chart_name': getattr(chart_config, 'name', 'Default Chart'),
            'chart_type': getattr(chart_config, 'chart_type', 'line'),
            'data': {
                'labels': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                'datasets': [
                    {
                        'label': 'Dataset 1',
                        'data': [65, 59, 80, 81, 56, 55],
                        'borderColor': '#ff6384',
                        'backgroundColor': 'rgba(255, 99, 132, 0.2)'
                    }
                ]
            },
            'metadata': {
                'time_range': time_range,
                'filters': filters or {},
                'dimensions': dimensions or [],
                'metrics': metrics or [],
                'generated_at': '2026-03-11T08:00:00Z'
            }
        }
    
    def aggregate_data_streaming(
        self, 
        queryset: QuerySet, 
        aggregation_config: Dict[str, Any],
        user_context: Optional[Dict[str, Any]] = None
    ) -> Iterator[Dict[str, Any]]:
        """
        Stream aggregated data in chunks to handle large datasets
        
        Args:
            queryset: Django QuerySet to aggregate
            aggregation_config: Configuration for aggregation operations
            user_context: User context for permission checks
            
        Yields:
            Dict containing aggregated data chunk
        """
        # Apply pagination to avoid memory issues
        paginator = Paginator(queryset, self.page_size)
        
        for page_num in paginator.page_range:
            try:
                page = paginator.page(page_num)
                page_data = list(page.object_list.values())
                
                # Process page data with aggregation config
                aggregated_chunk = self._process_aggregation_chunk(
                    page_data, 
                    aggregation_config,
                    user_context
                )
                
                if aggregated_chunk:
                    yield aggregated_chunk
                    
            except Exception as e:
                logger.error(f"Error processing page {page_num}: {e}")
                continue
    
    def aggregate_data_paginated(
        self,
        queryset: QuerySet,
        aggregation_config: Dict[str, Any],
        page: int = 1,
        page_size: Optional[int] = None,
        user_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Return paginated aggregated data
        
        Args:
            queryset: Django QuerySet to aggregate
            aggregation_config: Configuration for aggregation operations
            page: Page number to return (1-indexed)
            page_size: Override default page size
            user_context: User context for permission checks
            
        Returns:
            Dict containing paginated results and metadata
        """
        effective_page_size = page_size or self.page_size
        paginator = Paginator(queryset, effective_page_size)
        
        try:
            page_obj = paginator.page(page)
            page_data = list(page_obj.object_list.values())
            
            aggregated_data = self._process_aggregation_chunk(
                page_data,
                aggregation_config,
                user_context
            )
            
            return {
                'data': aggregated_data,
                'pagination': {
                    'current_page': page,
                    'page_size': effective_page_size,
                    'total_pages': paginator.num_pages,
                    'total_items': paginator.count,
                    'has_next': page_obj.has_next(),
                    'has_previous': page_obj.has_previous()
                }
            }
            
        except Exception as e:
            logger.error(f"Error in paginated aggregation: {e}")
            return {
                'data': [],
                'pagination': {
                    'current_page': page,
                    'page_size': effective_page_size,
                    'total_pages': 0,
                    'total_items': 0,
                    'has_next': False,
                    'has_previous': False
                },
                'error': str(e)
            }
    
    def _process_aggregation_chunk(
        self,
        data_chunk: List[Dict[str, Any]],
        aggregation_config: Dict[str, Any],
        user_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Process a single chunk of data according to aggregation configuration
        
        Args:
            data_chunk: List of data records to process
            aggregation_config: Aggregation configuration
            user_context: User context for security checks
            
        Returns:
            Processed and aggregated data
        """
        # Apply input validation
        validated_data = self._validate_input_data(data_chunk, aggregation_config)
        
        # Apply security filters based on user context
        if user_context:
            validated_data = self._apply_security_filters(validated_data, user_context)
        
        # Perform actual aggregation
        result = self._perform_aggregation(validated_data, aggregation_config)
        
        # Apply output escaping for XSS protection
        escaped_result = self._escape_output(result)
        
        return escaped_result
    
    def _validate_input_data(
        self,
        data: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Validate input data against expected schema
        
        Args:
            data: Input data to validate
            config: Validation configuration
            
        Returns:
            Validated data
        """
        # Basic validation - ensure data is not empty and has expected structure
        if not data:
            return []
            
        # Validate against expected fields if specified in config
        if 'expected_fields' in config:
            expected_fields = set(config['expected_fields'])
            validated_data = []
            for record in data:
                if isinstance(record, dict):
                    # Only include expected fields
                    filtered_record = {
                        k: v for k, v in record.items() 
                        if k in expected_fields
                    }
                    validated_data.append(filtered_record)
                else:
                    logger.warning(f"Skipping non-dict record: {record}")
            return validated_data
            
        return data
    
    def _apply_security_filters(
        self,
        data: List[Dict[str, Any]],
        user_context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Apply security filters based on user context
        
        Args:
            data: Data to filter
            user_context: User context containing roles, department, etc.
            
        Returns:
            Filtered data based on user permissions
        """
        # This is a simplified implementation
        # In practice, this would integrate with your auth system
        user_id = user_context.get('user_id')
        user_roles = user_context.get('roles', [])
        user_department = user_context.get('department')
        user_teams = user_context.get('teams', [])
        
        # Example: filter out sensitive fields based on roles
        sensitive_fields = ['salary', 'ssn', 'credit_card']
        admin_roles = ['admin', 'superuser', 'data_admin']
        
        if not any(role in admin_roles for role in user_roles):
            filtered_data = []
            for record in data:
                clean_record = {
                    k: v for k, v in record.items()
                    if k not in sensitive_fields
                }
                filtered_data.append(clean_record)
            return filtered_data
            
        return data
    
    def _perform_aggregation(
        self,
        data: List[Dict[str, Any]],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Perform actual aggregation operations
        
        Args:
            data: Data to aggregate
            config: Aggregation configuration
            
        Returns:
            Aggregated results
        """
        # Cache key for this aggregation
        cache_key = f"aggregation:{hash(str(config))}:{len(data)}"
        
        # Try to get from cache first
        cached_result = cache_service.get(cache_key)
        if cached_result is not None:
            return cached_result
        
        # Perform aggregation based on config
        aggregation_type = config.get('type', 'group_by')
        
        if aggregation_type == 'group_by':
            group_field = config.get('group_field')
            if not group_field:
                return {'error': 'group_field required for group_by aggregation'}
                
            result = {}
            for record in data:
                group_value = record.get(group_field)
                if group_value not in result:
                    result[group_value] = []
                result[group_value].append(record)
                
        elif aggregation_type == 'summary':
            metrics = config.get('metrics', [])
            result = {}
            for metric in metrics:
                field = metric.get('field')
                operation = metric.get('operation', 'count')
                
                if operation == 'count':
                    result[f"{field}_count"] = len([r for r in data if field in r])
                elif operation == 'sum':
                    result[f"{field}_sum"] = sum(r[field] for r in data if field in r and isinstance(r[field], (int, float)))
                elif operation == 'avg':
                    values = [r[field] for r in data if field in r and isinstance(r[field], (int, float))]
                    result[f"{field}_avg"] = sum(values) / len(values) if values else 0
                elif operation == 'min':
                    values = [r[field] for r in data if field in r and isinstance(r[field], (int, float))]
                    result[f"{field}_min"] = min(values) if values else None
                elif operation == 'max':
                    values = [r[field] for r in data if field in r and isinstance(r[field], (int, float))]
                    result[f"{field}_max"] = max(values) if values else None
                    
        else:
            result = {'data': data}
        
        # Cache the result
        cache_service.set(cache_key, result, ttl=config.get('cache_ttl', 3600))
        
        return result
    
    def _escape_output(self, data: Any) -> Any:
        """
        Escape output data to prevent XSS attacks
        
        Args:
            data: Data to escape
            
        Returns:
            Escaped data
        """
        import html
        
        if isinstance(data, str):
            return html.escape(data)
        elif isinstance(data, dict):
            return {k: self._escape_output(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._escape_output(item) for item in data]
        else:
            return data