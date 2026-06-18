# H5 Client Bug Fixes

**Date**: 2026-05-26
**Based on**: Test report from automated testing agent

---

## Critical Fixes

### C-1: Auth API paths missing `/api/` prefix
- **File**: `frontend/src/client-h5/api/auth.ts`
- **Fix**: Changed all 7 API paths from `/auth/...` to `/api/auth/...`
- **Status**: FIXED

### C-2: User registration requires authentication
- **File**: `users/views_api.py`
- **Fix**: Added `@permission_classes([AllowAny])` to `user_create` view; permission check only applies to authenticated users (anonymous users can self-register)
- **Status**: FIXED

## Major Fixes

### M-1: Product categories endpoint crashes (500)
- **File**: `products/views.py` (`product_categories`)
- **Fix**: Removed `is_active`, `icon`, `sort_order` references that don't exist on Category model; uses actual fields (`name`, `slug`, `description`, `parent`)
- **Status**: FIXED

### M-2/M-3: Display slides and quick-nav require auth
- **File**: `display/views.py`
- **Fix**: Added `@permission_classes([AllowAny])` to `slide_list`, `navigation_list`, and `quick_nav_list` views
- **Status**: FIXED

### M-4: Cart check-invalid endpoint does not exist
- **File**: `frontend/src/client-h5/api/cart.ts`
- **Fix**: Removed unused `checkInvalid` method (backend has no such endpoint)
- **Status**: FIXED

## Middleware Fix

### Public endpoints in GlobalAPIPermissionMiddleware
- **File**: `django_project/middleware/api_permissions.py`
- **Fix**: Added to public paths list:
  - `/api/auth/sms/send/`
  - `/api/auth/sms/login/`
  - `/api/auth/logout/`
  - `/api/users/create/`
  - `/api/display/slides/`
  - `/api/display/navigation/`
  - `/api/display/quick-nav/`
  - `/api/products/categories/`
- **Status**: FIXED

## Minor Fixes

### N-3: TabBar Badge uses antd instead of antd-mobile
- **File**: `frontend/src/client-h5/components/TabBar.tsx`
- **Fix**: Removed `antd` Badge import; uses antd-mobile TabBar's native `badge` prop instead
- **Status**: FIXED

### N-4: Checkout coupon selection non-functional
- **File**: `frontend/src/client-h5/pages/Checkout.tsx`
- **Fix**: Implemented toggle selection (click to select/deselect first available coupon)
- **Status**: FIXED

---

## Verification

All fixed endpoints verified via curl:

| Endpoint | Before | After |
|----------|--------|-------|
| `/api/auth/csrf/` | 200 | 200 |
| `/api/products/categories/` | 500 | 200 |
| `/api/display/slides/` | 401 | 200 |
| `/api/display/quick-nav/` | 401 | 200 |
| `/api/users/create/` | 401 | 400 (validation error, not auth) |
| `/api/auth/sms/send/` | 401 | 200 |

---

## Test Files

- Test report: `docs/client-h5-test-report.md`
- Test cases: `docs/client-h5-test-cases.md`
