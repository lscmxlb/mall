import React, { useState, useEffect } from 'react';
import { Select, Spin, message } from 'antd';
import type { SelectProps } from 'antd/es/select';
import { api } from '../services/api';

interface RelationSelectorProps extends SelectProps {
  model: string; // e.g., 'users', 'categories', 'tags'
  displayField?: string; // field to display (default: 'name' or 'username')
  valueField?: string; // field to use as value (default: 'id')
  searchField?: string; // field to search by (default: displayField)
  placeholder?: string;
  allowClear?: boolean;
  mode?: 'multiple' | 'tags' | undefined;
}

const RelationSelector: React.FC<RelationSelectorProps> = ({
  model,
  displayField = 'name',
  valueField = 'id',
  searchField,
  placeholder = `请选择${model}`,
  allowClear = true,
  mode,
  ...props
}) => {
  const [options, setOptions] = useState<{ label: string; value: any }[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchValue, setSearchValue] = useState('');

  // 获取显示字段的值
  const getDisplayValue = (item: any) => {
    if (displayField === 'username' && item.user_info) {
      return item.user_info.username;
    }
    return item[displayField] || item.name || item.username || item.title || String(item.id);
  };

  // 获取搜索字段
  const getSearchField = () => {
    return searchField || displayField;
  };

  // 加载选项数据
  const loadOptions = async (search?: string) => {
    try {
      setLoading(true);
      
      // 构建查询参数
      const params: Record<string, any> = {};
      if (search) {
        params.search = search;
      }
      
      // 特殊处理某些模型
      if (model === 'users') {
        params.page_size = 50; // 加载更多用户
      }
      
      const response = await api.get(`/${model}/`, params);
      const data = response.data.results || response.data;
      
      const formattedOptions = data.map((item: any) => ({
        label: getDisplayValue(item),
        value: item[valueField],
        key: item[valueField],
      }));
      
      setOptions(formattedOptions);
    } catch (error) {
      console.error(`加载${model}数据失败:`, error);
      message.error(`加载${model}数据失败`);
      setOptions([]);
    } finally {
      setLoading(false);
    }
  };

  // 初始加载
  useEffect(() => {
    loadOptions();
  }, []);

  // 处理搜索
  const handleSearch = (value: string) => {
    setSearchValue(value);
    if (value.trim()) {
      loadOptions(value.trim());
    } else {
      loadOptions();
    }
  };

  return (
    <Select
      {...props}
      options={options}
      loading={loading}
      onSearch={handleSearch}
      showSearch
      filterOption={false} // 禁用客户端过滤，使用服务端搜索
      placeholder={placeholder}
      allowClear={allowClear}
      mode={mode}
      notFoundContent={loading ? <Spin size="small" /> : '未找到匹配项'}
    />
  );
};

export default RelationSelector;