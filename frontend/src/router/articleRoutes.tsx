import { lazy } from 'react';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';

const ArticleList = lazy(() => import('../views/articles/ArticleList'));
const ArticleCreate = lazy(() => import('../views/articles/ArticleCreate'));
const ArticleEdit = lazy(() => import('../views/articles/ArticleEdit'));
const ArticleDetail = lazy(() => import('../views/articles/ArticleDetail'));

export const articleRoutes = [
  {
    path: '/articles',
    element: <ArticleList />,
  },
  {
    path: '/articles/create',
    element: <ArticleCreate />,
  },
  {
    path: '/articles/:id/edit',
    element: <ArticleEdit />,
  },
  {
    path: '/articles/:id',
    element: <ArticleDetail />,
  },
];