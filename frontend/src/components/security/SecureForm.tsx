import React from 'react';
import { Form, Input, Button, message, FormInstance } from 'antd';
import { validateInput } from '@/utils/securityUtils';

interface SecureFormItemProps {
  name: string;
  label?: string;
  required?: boolean;
  maxLength?: number;
  allowHtml?: boolean;
  allowedTags?: string[];
  pattern?: RegExp;
  component?: React.ReactNode;
}

interface SecureFormProps {
  form?: FormInstance;
  onFinish: (values: any) => void;
  children: React.ReactNode;
  className?: string;
}

export const SecureFormItem: React.FC<SecureFormItemProps> = ({
  name,
  label,
  required = false,
  maxLength = 500,
  allowHtml = false,
  allowedTags = [],
  pattern,
  component,
  ...rest
}) => {
  return (
    <Form.Item
      name={name}
      label={label}
      rules={[
        { 
          required, 
          message: `${label || name}为必填项` 
        },
        {
          validator: (_, value) => {
            if (value === undefined || value === null) {
              return Promise.resolve();
            }
            
            const validation = validateInput(String(value), {
              maxLength,
              allowHtml,
              allowedTags,
              pattern,
              required
            });
            
            if (!validation.isValid) {
              return Promise.reject(new Error(validation.errors.join(', ')));
            }
            
            return Promise.resolve();
          }
        }
      ]}
      {...rest}
    >
      {component || <Input />}
    </Form.Item>
  );
};

export const SecureForm: React.FC<SecureFormProps> = ({ 
  form, 
  onFinish, 
  children, 
  className 
}) => {
  const [internalForm] = Form.useForm();
  const usedForm = form || internalForm;

  const handleFinish = async (values: any) => {
    try {
      // Validate all values before submission
      const validatedValues: Record<string, any> = {};
      
      for (const [key, value] of Object.entries(values)) {
        if (typeof value === 'string') {
          const validation = validateInput(value, {
            maxLength: 1000,
            allowHtml: false,
            required: false
          });
          
          if (!validation.isValid) {
            message.error(`字段 ${key} 验证失败`);
            return;
          }
          
          validatedValues[key] = validation.sanitized;
        } else {
          validatedValues[key] = value;
        }
      }
      
      await onFinish(validatedValues);
    } catch (error) {
      console.error('Secure form submission error:', error);
      message.error('表单提交失败');
    }
  };

  return (
    <Form 
      form={usedForm} 
      onFinish={handleFinish} 
      layout="vertical"
      className={className}
    >
      {children}
    </Form>
  );
};