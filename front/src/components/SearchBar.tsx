import React, { useState } from 'react';
import { SearchBar as AntdSearchBar } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';

interface SearchBarProps {
  placeholder?: string;
  onSearch?: (value: string) => void;
}

export default function SearchBar({ placeholder = '搜索商品', onSearch }: SearchBarProps) {
  const navigate = useNavigate();
  const [value, setValue] = useState('');

  const handleSearch = (val: string) => {
    if (val.trim()) {
      if (onSearch) {
        onSearch(val.trim());
      } else {
        navigate(`/h5/products?q=${encodeURIComponent(val.trim())}`);
      }
    }
  };

  return (
    <div className="h5-search-bar">
      <AntdSearchBar
        value={value}
        placeholder={placeholder}
        onChange={setValue}
        onSearch={handleSearch}
        onCancel={() => {}}
        showCancelButton={false}
      />
    </div>
  );
}
