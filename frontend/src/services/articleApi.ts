import axios from 'axios';
import { api } from './api';

// 文章相关API
export const articleApi = {
  list: () => api.get('/articles/'),
  create: (data: any) => api.post('/articles/create/', data),
  detail: (id: number) => api.get(`/articles/${id}/`),
  update: (id: number, data: any) => api.put(`/articles/${id}/update/`, data),
  delete: (id: number) => api.delete(`/articles/${id}/delete/`),
  comments: (articleId: number) => api.get(`/articles/${articleId}/comments/`),
  commentCreate: (articleId: number, data: any) => api.post(`/articles/${articleId}/comments/create/`, data),
};