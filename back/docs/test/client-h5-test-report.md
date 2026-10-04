# H5 Client Test Report

**Date**: 2026-05-26
**Tester**: Claude Code (Automated)
**Test Environment**:
- Backend: Django (WSGIServer) on port 8020
- Frontend: Vite + React + antd-mobile on port 3300
- H5 Client: 34 files under `/frontend/src/client-h5/`
- Database: 24 products, multiple merchants

---

## Test Results

### Phase 1: Code Verification

| ID | Feature | Expected | Actual | Status |
|----|---------|----------|--------|--------|
| TC-001 | File count | 34 files created | 34 files found | PASS |
| TC-002 | All files non-empty | No zero-byte files | All files have content | PASS |
| TC-003 | App.tsx imports | All 16 page imports resolve | All imports point to existing files | PASS |
| TC-004 | Router config | Valid HashRouter with routes | 18 routes defined, wildcard fallback | PASS |
| TC-005 | main.tsx entry | Imports App and CSS | Correct imports, `#root` element | PASS |
| TC-006 | h5.html meta tags | Mobile viewport meta | `width=device-width, maximum-scale=1.0, user-scalable=no` + Apple web-app meta | PASS |
| TC-007 | vite.config.ts | Multi-entry + proxy | `h5: './h5.html'` entry, proxy `/api` to `:8020` | PASS |
| TC-008 | API client CSRF | Reads csrftoken cookie | `getCsrfToken()` parses cookie correctly | PASS |

### Phase 2: Backend API Verification

| ID | Endpoint | Expected | Actual | Status |
|----|----------|----------|--------|--------|
| TC-009 | GET `/api/products/?page=1` | 200, paginated results | 200, `{count: 24, page: 1, page_size: 20, results: [...]}` | PASS |
| TC-010 | GET `/api/products/categories/` | 200, category tree | **500 FieldError** - `is_active` field missing on Category model | FAIL |
| TC-011 | GET `/api/display/slides/` | 200, slide list | **401** - requires auth (global `IsAuthenticated` default, no `AllowAny` override) | FAIL |
| TC-012 | GET `/api/auth/csrf/` | 200, CSRF cookie set | 200, `{"message": "CSRF cookie set"}` with `csrftoken` cookie | PASS |
| TC-013 | POST `/api/users/create/` | 201, user created (AllowAny) | **401** - endpoint requires auth (DRF view with global `IsAuthenticated`, no override) | FAIL |
| TC-014 | POST `/api/auth/sms/send/` | 200, SMS sent | **401** - view is plain Django function but auth middleware blocks anonymous | FAIL |
| TC-015 | GET `/api/cart/items/` | 401 without auth | 401 (correct) | PASS |
| TC-016 | POST `/api/orders/create/` | 401 without auth | 401 (correct) | PASS |
| TC-017 | GET `/api/coupons/` | 200 (or 401 if requires auth) | 401 - requires auth (explicit `IsAuthenticated` on coupon views) | PASS |
| TC-018 | GET `/api/auth/check-session/` | Returns valid/false for anon | `{"valid": false}` | PASS |

### Phase 3: Frontend Code Analysis

| ID | Feature | Expected | Actual | Status |
|----|---------|----------|--------|--------|
| TC-019 | Auth API paths | Match Django `/api/auth/...` | Client uses `/auth/csrf/`, `/auth/login/`, etc. (missing `/api/` prefix) | FAIL |
| TC-020 | Product API paths | Match Django `/api/products/...` | All paths start with `/api/products/...` | PASS |
| TC-021 | Cart API paths | Match Django `/api/cart/...` | All paths start with `/api/cart/...` | PASS |
| TC-022 | Order API paths | Match Django `/api/orders/...` | All paths match except express uses `/api/order/` (singular) - this matches backend | PASS |
| TC-023 | Coupon API paths | Match Django `/api/coupons/...` | All paths start with `/api/coupons/...` | PASS |
| TC-024 | User API paths | Match Django `/api/users/...` | All paths start with `/api/users/...` | PASS |
| TC-025 | Interaction API paths | Match Django `/api/interaction/...` | Paths match backend | PASS |
| TC-026 | CSRF on mutations | X-CSRFToken header on POST/PUT/PATCH | `csrfFetch()` adds header for non-GET requests | PASS |
| TC-027 | 401 redirect | Redirect to `/h5/login` on 401 | `localStorage` cleared + `window.location.href` redirect | PASS |
| TC-028 | Media URL normalization | Relative URLs prefixed with origin | `mediaUrl()` function handles relative URLs | PASS |
| TC-029 | Cart check-invalid | Endpoint should exist | Client defines `cartApi.checkInvalid` but backend has NO such endpoint | FAIL |

### Phase 4: Integration Analysis

| ID | Flow | Expected | Actual | Status |
|----|------|----------|--------|--------|
| TC-030 | Auth flow | Login -> session cookie -> API calls | `useAuth` hook manages session, but auth API paths missing `/api/` prefix | FAIL |
| TC-031 | Cart -> Checkout | Cart items flow to checkout | Checkout loads cart, previews order, creates order, clears cart. Logic correct. | PASS |
| TC-032 | Registration | Anonymous user can register | Backend `/api/users/create/` requires auth (chicken-and-egg problem) | FAIL |
| TC-033 | Home page data | Slides + nav + products load | Slides/nav endpoints require auth; products work | FAIL |
| TC-034 | TabBar visibility | Shows on main pages only | Only visible on `/h5`, `/h5/products`, `/h5/cart`, `/h5/user` | PASS |

---

## Issues Found

### Critical (blocks core functionality)

| # | Issue | Location | Impact |
|---|-------|----------|--------|
| C-1 | **Auth API paths missing `/api/` prefix** | `client-h5/api/auth.ts` | All auth calls (`/auth/csrf/`, `/auth/login/`, `/auth/logout/`, `/auth/user/`, `/auth/check-session/`, `/auth/sms/send/`, `/auth/sms/login/`) will NOT be proxied by Vite dev server (proxy only forwards `/api/*`). In dev mode, these requests will hit the Vite server on port 3300 and return 404 or serve `h5.html`. The browser will never reach the Django backend on port 8020. **This breaks the entire authentication flow in development.** |
| C-2 | **User registration requires authentication** | `users/views_api.py` (`user_create` view) + H5 `Register.tsx` | The `/api/users/create/` endpoint uses global `IsAuthenticated` default with no `AllowAny` override. The H5 Register page tries to POST to this endpoint without being logged in, which is impossible. Users cannot create accounts. |

### Major (significant feature broken)

| # | Issue | Location | Impact |
|---|-------|----------|--------|
| M-1 | **Product categories endpoint crashes (500)** | `products/views.py` (`product_categories`) | The view calls `Category.objects.filter(is_active=True)` but the `content.models.Category` model has no `is_active` field (only `name`, `slug`, `description`, `parent`). This returns a 500 error. The product list/category page will fail to load categories. |
| M-2 | **Display slides endpoint requires auth** | `display/views.py` (`slide_list`) | The slide_list view has `@api_view` decorator but no `@permission_classes([AllowAny])` override, so it inherits global `IsAuthenticated`. The H5 home page fetches slides on load but will always get 401, so no banner/carousel will appear. |
| M-3 | **Display quick-nav endpoint requires auth** | `display/views.py` (`quick_nav_list` - inferred) | Same issue as slides. Home page quick navigation grid will not render for anonymous users. |
| M-4 | **Cart check-invalid endpoint does not exist** | `client-h5/api/cart.ts` references `/api/cart/check-invalid/` | The client defines a `checkInvalid` method calling an endpoint that the backend never created. Calling this will return 404. |

### Minor (cosmetic or low-impact)

| # | Issue | Location | Impact |
|---|-------|----------|--------|
| N-1 | **Coupon list requires auth** | `coupon/views.py` | `couponApi.getList()` calls `/api/coupons/` which requires auth. If the app wants to show available coupons to anonymous users (e.g., on a coupons page), this won't work. May be intentional. |
| N-2 | **Interaction endpoints require auth** | `interaction/views.py` | Hot search terms (`/api/interaction/search/hot/`) and browse history require auth. This may be intentional, but search experience is degraded for anonymous users. |
| N-3 | **TabBar Badge uses antd instead of antd-mobile** | `client-h5/components/TabBar.tsx` | Imports `Badge` from `antd` (desktop library) instead of a native antd-mobile component. This may cause bundle bloat or styling inconsistencies. |
| N-4 | **Checkout coupon selection is non-functional** | `client-h5/pages/Checkout.tsx` | The coupon section has `onClick={() => {}}` (empty handler). Users can see coupons but cannot select one for the order. |
| N-5 | **SMS login sends phone number as username** | `Register.tsx` line 19 | Registration uses `phone: values.phone || values.username` as the phone field, but the backend user creation view may not handle this correctly depending on the serializer. |

---

## Summary

### Overall Assessment: **Not Production Ready**

The H5 client has a solid foundation with proper file structure, routing, and UI components. However, there are **2 critical bugs** and **4 major issues** that prevent the application from functioning:

1. **Authentication is completely broken in dev mode** (C-1) because the auth API paths in the client are missing the `/api/` prefix required by Vite's proxy configuration. This means no login, no registration, no session management.

2. **User registration is impossible** (C-2) because the backend endpoint requires authentication -- a circular dependency.

3. **The home page will not display slides or navigation** (M-2, M-3) because those public endpoints lack `AllowAny` permissions.

4. **The category page crashes** (M-1) because of a model/view mismatch.

### Recommendations (Priority Order)

1. **Fix C-1**: Change all auth API paths in `client-h5/api/auth.ts` from `/auth/...` to `/api/auth/...` to match the Django URL configuration and Vite proxy rules.

2. **Fix C-2**: Add `@permission_classes([AllowAny])` to the `user_create` view in `users/views_api.py`, or create a separate public registration endpoint.

3. **Fix M-1**: Either add `is_active` field to the `Category` model or change `product_categories` view to use a different filter (e.g., just `Category.objects.all()`).

4. **Fix M-2/M-3**: Add `@permission_classes([AllowAny])` to `slide_list` and `quick_nav_list` views in `display/views.py`.

5. **Fix M-4**: Either implement the `/api/cart/check-invalid/` endpoint or remove the unused `checkInvalid` method from the client.

6. **Fix N-4**: Implement coupon selection logic in the checkout page or remove the UI element.

---

## Files Analyzed

- 34 frontend files: `/home/liu/django_project/django/frontend/src/client-h5/`
- HTML entry: `/home/liu/django_project/django/frontend/h5.html`
- Vite config: `/home/liu/django_project/django/frontend/vite.config.ts`
- Django URL config: `/home/liu/django_project/django/django_project/urls.py`
- Auth views: `/home/liu/django_project/django/authentication/views.py`
- User views: `/home/liu/django_project/django/users/views_api.py`
- Product views: `/home/liu/django_project/django/products/views.py`
- Display views: `/home/liu/django_project/django/display/views.py`
- Cart views: `/home/liu/django_project/django/cart/urls.py`
- Category model: `/home/liu/django_project/django/content/models.py`
- Settings: `/home/liu/django_project/django/django_project/settings.py`
