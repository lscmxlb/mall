import { escapeHtml, sanitizeCsvField } from '../utils/securityUtils';

/**
 * 安全的数据导出服务
 * 提供CSV和PDF导出功能，包含XSS防护和数据验证
 */
export class DataExportService {
  /**
   * 安全导出CSV文件
   * @param data 要导出的数据数组
   * @param filename 导出的文件名（不包含扩展名）
   * @param headers 可选的列标题
   * @returns Promise<void>
   */
  static async exportToCSV(
    data: Record<string, any>[],
    filename: string,
    headers?: string[]
  ): Promise<void> {
    try {
      // 验证输入参数
      if (!Array.isArray(data)) {
        throw new Error('Invalid data: expected array');
      }
      
      if (!filename || typeof filename !== 'string') {
        throw new Error('Invalid filename');
      }

      // 清理和验证文件名
      const safeFilename = this.sanitizeFilename(filename);
      
      // 如果没有提供headers，从数据中推断
      let columnHeaders = headers;
      if (!columnHeaders && data.length > 0) {
        columnHeaders = Object.keys(data[0]);
      }
      
      // 构建CSV内容
      let csvContent = '';
      
      // 添加标题行
      if (columnHeaders && columnHeaders.length > 0) {
        const safeHeaders = columnHeaders.map(header => 
          sanitizeCsvField(escapeHtml(String(header)))
        );
        csvContent += safeHeaders.join(',') + '\n';
      }
      
      // 添加数据行
      for (const row of data) {
        if (typeof row !== 'object' || row === null) {
          continue; // 跳过无效行
        }
        
        const rowData = [];
        for (const key of columnHeaders || Object.keys(row)) {
          const value = row[key];
          const safeValue = sanitizeCsvField(
            escapeHtml(String(value ?? ''))
          );
          rowData.push(safeValue);
        }
        csvContent += rowData.join(',') + '\n';
      }
      
      // 创建并下载文件
      this.downloadFile(csvContent, `${safeFilename}.csv`, 'text/csv;charset=utf-8;');
    } catch (error) {
      console.error('CSV export failed:', error);
      throw new Error(`Export failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  }

  /**
   * 安全导出PDF文件（使用浏览器打印功能）
   * @param content 要导出的HTML内容
   * @param filename 导出的文件名
   * @returns Promise<void>
   */
  static async exportToPDF(content: string, filename: string): Promise<void> {
    try {
      if (!content || typeof content !== 'string') {
        throw new Error('Invalid content for PDF export');
      }
      
      if (!filename || typeof filename !== 'string') {
        throw new Error('Invalid filename');
      }

      // 清理和验证文件名
      const safeFilename = this.sanitizeFilename(filename);
      
      // 创建一个隐藏的iframe用于PDF生成
      const iframe = document.createElement('iframe');
      iframe.style.display = 'none';
      document.body.appendChild(iframe);
      
      const doc = iframe.contentDocument || iframe.contentWindow?.document;
      if (!doc) {
        throw new Error('Failed to create iframe document');
      }
      
      // 构建安全的HTML内容
      const safeContent = `
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <title>${escapeHtml(safeFilename)}</title>
          <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            table { border-collapse: collapse; width: 100%; }
            th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
            th { background-color: #f2f2f2; }
          </style>
        </head>
        <body>
          ${escapeHtml(content)}
        </body>
        </html>
      `;
      
      doc.open();
      doc.write(safeContent);
      doc.close();
      
      // 触发打印（用户可以选择保存为PDF）
      iframe.contentWindow?.focus();
      iframe.contentWindow?.print();
      
      // 清理
      setTimeout(() => {
        document.body.removeChild(iframe);
      }, 1000);
    } catch (error) {
      console.error('PDF export failed:', error);
      throw new Error(`PDF export failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  }

  /**
   * 下载文件的通用方法
   * @param content 文件内容
   * @param filename 文件名
   * @param mimeType MIME类型
   */
  private static downloadFile(content: string, filename: string, mimeType: string): void {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.style.visibility = 'hidden';
    
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    
    // 清理URL对象
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /**
   * 清理文件名，移除危险字符
   * @param filename 原始文件名
   * @returns 安全的文件名
   */
  private static sanitizeFilename(filename: string): string {
    // 移除路径分隔符和危险字符
    return filename
      .replace(/[<>:"/\\|?*\x00-\x1f]/g, '_') // 移除Windows非法字符
      .replace(/^\.+/, '') // 移除开头的点
      .replace(/\s+$/, '') // 移除结尾的空格
      .substring(0, 255) // 限制长度
      || 'export'; // 如果结果为空，使用默认名称
  }

  /**
   * 验证导出数据的安全性
   * @param data 要验证的数据
   * @returns boolean 是否安全
   */
  static validateExportData(data: any): boolean {
    if (!Array.isArray(data)) {
      return false;
    }
    
    // 检查数据量是否过大
    if (data.length > 10000) {
      console.warn('Large dataset detected, consider pagination');
      return true; // 允许但警告
    }
    
    // 检查每个字段是否包含潜在的XSS内容
    for (const item of data) {
      if (typeof item !== 'object' || item === null) {
        continue;
      }
      
      for (const [key, value] of Object.entries(item)) {
        const stringValue = String(value);
        // 检查是否包含脚本标签或事件处理器
        if (/<script/i.test(stringValue) || 
            /on\w+\s*=/i.test(stringValue) || 
            /javascript:/i.test(stringValue)) {
          console.warn('Potential XSS content detected in export data:', key, value);
          return false;
        }
      }
    }
    
    return true;
  }
}

export default DataExportService;