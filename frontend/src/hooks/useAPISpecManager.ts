import { useState, useEffect, useCallback } from 'react';
import { APISpec, APISpecFormData, APIEndpoint, APIParameter, APIResponse } from '../types/apiManagement';
import { apiManagementService } from '../services';
import { message } from 'antd';

/**
 * Custom hook for managing API specifications
 * Provides all necessary state and functions for the APISpecManager component
 */
export const useAPISpecManager = () => {
  // State for API specs
  const [apiSpecs, setApiSpecs] = useState<APISpec[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [selectedSpec, setSelectedSpec] = useState<APISpec | null>(null);
  const [isModalVisible, setIsModalVisible] = useState<boolean>(false);
  const [isEditing, setIsEditing] = useState<boolean>(false);
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [filteredSpecs, setFilteredSpecs] = useState<APISpec[]>([]);

  /**
   * Fetch all API specifications
   */
  const fetchAPISpecs = useCallback(async () => {
    try {
      setLoading(true);
      const specs = await apiManagementService.getAPISpecs();
      setApiSpecs(specs);
      setFilteredSpecs(specs);
    } catch (error) {
      console.error('Failed to fetch API specs:', error);
      message.error('Failed to load API specifications');
    } finally {
      setLoading(false);
    }
  }, []);

  /**
   * Create a new API specification
   */
  const createAPISpec = async (formData: APISpecFormData) => {
    try {
      const newSpec = await apiManagementService.createAPISpec(formData);
      setApiSpecs([...apiSpecs, newSpec]);
      setFilteredSpecs([...filteredSpecs, newSpec]);
      message.success('API specification created successfully');
      return newSpec;
    } catch (error) {
      console.error('Failed to create API spec:', error);
      message.error('Failed to create API specification');
      throw error;
    }
  };

  /**
   * Update an existing API specification
   */
  const updateAPISpec = async (id: string, formData: APISpecFormData) => {
    try {
      const updatedSpec = await apiManagementService.updateAPISpec(id, formData);
      const updatedSpecs = apiSpecs.map(spec => 
        spec.id === id ? updatedSpec : spec
      );
      setApiSpecs(updatedSpecs);
      setFilteredSpecs(updatedSpecs);
      setSelectedSpec(updatedSpec);
      message.success('API specification updated successfully');
      return updatedSpec;
    } catch (error) {
      console.error('Failed to update API spec:', error);
      message.error('Failed to update API specification');
      throw error;
    }
  };

  /**
   * Delete an API specification
   */
  const deleteAPISpec = async (id: string) => {
    try {
      await apiManagementService.deleteAPISpec(id);
      const updatedSpecs = apiSpecs.filter(spec => spec.id !== id);
      setApiSpecs(updatedSpecs);
      setFilteredSpecs(updatedSpecs);
      if (selectedSpec && selectedSpec.id === id) {
        setSelectedSpec(null);
      }
      message.success('API specification deleted successfully');
    } catch (error) {
      console.error('Failed to delete API spec:', error);
      message.error('Failed to delete API specification');
      throw error;
    }
  };

  /**
   * Import API specification from file
   */
  const importAPISpec = async (file: File) => {
    try {
      const importedSpec = await apiManagementService.importAPISpec(file);
      setApiSpecs([...apiSpecs, importedSpec]);
      setFilteredSpecs([...filteredSpecs, importedSpec]);
      message.success('API specification imported successfully');
      return importedSpec;
    } catch (error) {
      console.error('Failed to import API spec:', error);
      message.error('Failed to import API specification');
      throw error;
    }
  };

  /**
   * Export API specification to file
   */
  const exportAPISpec = async (id: string) => {
    try {
      const spec = apiSpecs.find(s => s.id === id);
      if (!spec) {
        throw new Error('API specification not found');
      }
      await apiManagementService.exportAPISpec(spec);
      message.success('API specification exported successfully');
    } catch (error) {
      console.error('Failed to export API spec:', error);
      message.error('Failed to export API specification');
      throw error;
    }
  };

  /**
   * Validate API specification
   */
  const validateAPISpec = async (spec: APISpec) => {
    try {
      const validationResults = await apiManagementService.validateAPISpec(spec);
      if (validationResults.isValid) {
        message.success('API specification is valid');
      } else {
        message.warning('API specification has validation issues');
      }
      return validationResults;
    } catch (error) {
      console.error('Failed to validate API spec:', error);
      message.error('Failed to validate API specification');
      throw error;
    }
  };

  /**
   * Publish API specification
   */
  const publishAPISpec = async (id: string) => {
    try {
      const publishedSpec = await apiManagementService.publishAPISpec(id);
      const updatedSpecs = apiSpecs.map(spec => 
        spec.id === id ? publishedSpec : spec
      );
      setApiSpecs(updatedSpecs);
      setFilteredSpecs(updatedSpecs);
      setSelectedSpec(publishedSpec);
      message.success('API specification published successfully');
      return publishedSpec;
    } catch (error) {
      console.error('Failed to publish API spec:', error);
      message.error('Failed to publish API specification');
      throw error;
    }
  };

  /**
   * Unpublish API specification
   */
  const unpublishAPISpec = async (id: string) => {
    try {
      const unpublishedSpec = await apiManagementService.unpublishAPISpec(id);
      const updatedSpecs = apiSpecs.map(spec => 
        spec.id === id ? unpublishedSpec : spec
      );
      setApiSpecs(updatedSpecs);
      setFilteredSpecs(updatedSpecs);
      setSelectedSpec(unpublishedSpec);
      message.success('API specification unpublished successfully');
      return unpublishedSpec;
    } catch (error) {
      console.error('Failed to unpublish API spec:', error);
      message.error('Failed to unpublish API specification');
      throw error;
    }
  };

  /**
   * Handle search functionality
   */
  useEffect(() => {
    if (!searchTerm) {
      setFilteredSpecs(apiSpecs);
    } else {
      const filtered = apiSpecs.filter(spec => 
        spec.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        spec.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
        spec.version.toLowerCase().includes(searchTerm.toLowerCase())
      );
      setFilteredSpecs(filtered);
    }
  }, [searchTerm, apiSpecs]);

  /**
   * Initialize the hook
   */
  useEffect(() => {
    fetchAPISpecs();
  }, [fetchAPISpecs]);

  return {
    // State
    apiSpecs,
    filteredSpecs,
    loading,
    selectedSpec,
    isModalVisible,
    isEditing,
    searchTerm,
    
    // Setters
    setSelectedSpec,
    setIsModalVisible,
    setIsEditing,
    setSearchTerm,
    
    // Actions
    fetchAPISpecs,
    createAPISpec,
    updateAPISpec,
    deleteAPISpec,
    importAPISpec,
    exportAPISpec,
    validateAPISpec,
    publishAPISpec,
    unpublishAPISpec,
  };
};

export default useAPISpecManager;