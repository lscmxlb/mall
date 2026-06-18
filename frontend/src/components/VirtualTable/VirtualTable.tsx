import React, { useMemo } from 'react';
import { Table, TableProps } from 'antd';
import { FixedSizeList as List, ListChildComponentProps } from 'react-window';
import AutoSizer from 'react-virtualized-auto-sizer';

interface VirtualTableProps<T> extends TableProps<T> {
  height?: number;
  rowHeight?: number;
}

const VirtualTable = <T extends object>({
  columns,
  dataSource,
  height = 400,
  rowHeight = 54,
  ...rest
}: VirtualTableProps<T>) => {
  const RenderRow = ({ index, style }: ListChildComponentProps) => {
    const record = dataSource?.[index];
    if (!record) return null;
    
    return (
      <div style={style}>
        <Table
          {...rest}
          columns={columns}
          dataSource={[record]}
          pagination={false}
          showHeader={index === 0}
        />
      </div>
    );
  };

  const Container = ({ children }: { children: React.ReactNode }) => {
    return (
      <div>
        {children}
      </div>
    );
  };

  return (
    <AutoSizer disableHeight>
      {({ width }) => (
        <List
          height={height}
          itemCount={dataSource?.length || 0}
          itemSize={rowHeight}
          width={width}
        >
          {RenderRow}
        </List>
      )}
    </AutoSizer>
  );
};

export default VirtualTable;