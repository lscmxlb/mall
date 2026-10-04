# H5 Client Test Cases

**Date**: 2026-05-26

---

## Authentication Module

### TC-001: Username/Password Login
- **Module**: Auth
- **Description**: User can log in with username and password
- **Preconditions**: User account exists in database
- **Steps**:
  1. Navigate to `/h5/login`
  2. Select "密码登录" tab
  3. Enter valid username
  4. Enter valid password
  5. Click "登录" button
- **Expected Result**: Success toast shown, redirected to `/h5`
- **Priority**: P0

### TC-002: SMS Login
- **Module**: Auth
- **Description**: User can log in with phone number and SMS code
- **Preconditions**: SMS service is configured
- **Steps**:
  1. Navigate to `/h5/login`
  2. Select "验证码登录" tab
  3. Enter valid phone number
  4. Click "获取验证码"
  5. Enter received SMS code
  6. Click "登录" button
- **Expected Result**: Success toast shown, redirected to `/h5`
- **Priority**: P0

### TC-003: User Registration
- **Module**: Auth
- **Description**: Anonymous user can create a new account
- **Preconditions**: None (anonymous user)
- **Steps**:
  1. Navigate to `/h5/register`
  2. Enter username
  3. Enter password (min 6 chars)
  4. Enter confirm password (must match)
  5. Optionally enter nickname and phone
  6. Click "注册" button
- **Expected Result**: User created, saved to localStorage, redirected to `/h5`
- **Priority**: P0

### TC-004: Session Check on App Load
- **Module**: Auth
- **Description**: App checks existing session on startup
- **Preconditions**: User previously logged in
- **Steps**:
  1. Clear page cache but keep cookies/localStorage
  2. Navigate to `/h5`
  3. Observe auth state
- **Expected Result**: `useAuth` hook restores user from `h5_user` localStorage, calls `checkSession`, updates state
- **Priority**: P0

### TC-005: Logout
- **Module**: Auth
- **Description**: User can log out
- **Preconditions**: User is logged in
- **Steps**:
  1. Navigate to `/h5/settings` or user page
  2. Click logout button
  3. Observe auth state
- **Expected Result**: `h5_user` cleared from localStorage, `authApi.logout()` called, user set to null
- **Priority**: P1

### TC-006: CSRF Token Handling
- **Module**: Auth
- **Description**: CSRF token is obtained and sent with mutations
- **Preconditions**: None
- **Steps**:
  1. Call `authApi.getCsrf()`
  2. Verify `csrftoken` cookie is set
  3. Make a POST request
  4. Verify `X-CSRFToken` header is included
- **Expected Result**: CSRF cookie set on GET, header included on POST/PUT/PATCH/DELETE
- **Priority**: P0

---

## Products Module

### TC-007: Product List with Pagination
- **Module**: Products
- **Description**: Products load with infinite scroll pagination
- **Preconditions**: Products exist in database
- **Steps**:
  1. Navigate to `/h5` or `/h5/products`
  2. Observe product cards loading
  3. Scroll to bottom
  4. Observe infinite scroll loading more products
- **Expected Result**: Products displayed in cards, pagination works, hasMore correct
- **Priority**: P0

### TC-008: Product Detail
- **Module**: Products
- **Description**: Clicking a product shows detail page
- **Preconditions**: Products exist
- **Steps**:
  1. Navigate to `/h5`
  2. Click on any product card
- **Expected Result**: Navigated to `/h5/products/{id}`, product detail displayed
- **Priority**: P0

### TC-009: Product Categories
- **Module**: Products
- **Description**: Category tree loads for sidebar filtering
- **Preconditions**: Categories exist in database
- **Steps**:
  1. Navigate to `/h5/products`
  2. Observe category sidebar
- **Expected Result**: Category tree displayed with parent-child relationships
- **Priority**: P1

### TC-010: Product Search
- **Module**: Products
- **Description**: Search products by keyword
- **Preconditions**: Products exist
- **Steps**:
  1. Click search bar on home page
  2. Enter search keyword
  3. Submit search
- **Expected Result**: Filtered product list displayed matching keyword
- **Priority**: P0

### TC-011: Toggle Favorite
- **Module**: Products
- **Description**: User can toggle product favorite status
- **Preconditions**: User is logged in
- **Steps**:
  1. On any product card, click the heart icon
  2. Observe toast message
- **Expected Result**: Favorite toggled, "已切换收藏" toast shown
- **Priority**: P1

### TC-012: Browse History
- **Module**: Products
- **Description**: Viewing a product records browse history
- **Preconditions**: User is logged in, has viewed products
- **Steps**:
  1. View product detail page
  2. Navigate to `/h5/history`
- **Expected Result**: Recently viewed products displayed
- **Priority**: P2

---

## Cart Module

### TC-013: Add to Cart
- **Module**: Cart
- **Description**: User can add products to cart
- **Preconditions**: User is logged in, products exist
- **Steps**:
  1. Navigate to product detail
  2. Click "Add to Cart" button
  3. Observe cart badge count
- **Expected Result**: Item added, cart count badge updates
- **Priority**: P0

### TC-014: View Cart
- **Module**: Cart
- **Description**: Cart page displays all items
- **Preconditions**: Items in cart
- **Steps**:
  1. Click cart tab in TabBar
- **Expected Result**: All cart items displayed with image, name, price, quantity stepper
- **Priority**: P0

### TC-015: Update Cart Quantity
- **Module**: Cart
- **Description**: User can change item quantity in cart
- **Preconditions**: Items in cart
- **Steps**:
  1. Navigate to `/h5/cart`
  2. Use stepper to increase/decrease quantity
  3. Observe subtotal update
- **Expected Result**: Quantity updated on server, subtotal recalculated, cart count badge updated
- **Priority**: P0

### TC-016: Remove Cart Item
- **Module**: Cart
- **Description**: User can remove items from cart
- **Preconditions**: Items in cart
- **Steps**:
  1. Navigate to `/h5/cart`
  2. Click "删除" on an item
- **Expected Result**: Item removed, "已删除" toast shown, cart reloaded
- **Priority**: P1

### TC-017: Select/Deselect Cart Items
- **Module**: Cart
- **Description**: User can select items for checkout
- **Preconditions**: Items in cart
- **Steps**:
  1. Navigate to `/h5/cart`
  2. Toggle individual item checkboxes
  3. Toggle "全选" checkbox
- **Expected Result**: Selection state updates, bottom bar shows selected count and total
- **Priority**: P1

---

## Checkout Module

### TC-018: Checkout Flow
- **Module**: Orders
- **Description**: Complete checkout from cart to order
- **Preconditions**: User logged in, items in cart, address saved
- **Steps**:
  1. Navigate to `/h5/cart`
  2. Select items
  3. Click "结算" button
  4. On checkout page, verify address, items, total
  5. Select payment method
  6. Click "提交订单"
- **Expected Result**: Order created, success toast, redirected to `/h5/orders`, cart cleared
- **Priority**: P0

### TC-019: Order Preview
- **Module**: Orders
- **Description**: Checkout page previews order total
- **Preconditions**: Items in cart
- **Steps**:
  1. Navigate to `/h5/checkout`
  2. Observe order preview section
- **Expected Result**: Item total, discount, final amount displayed
- **Priority**: P0

### TC-020: Address Required
- **Module**: Orders
- **Description**: Cannot checkout without address
- **Preconditions**: No saved address
- **Steps**:
  1. Navigate to `/h5/checkout`
  2. Click "提交订单"
- **Expected Result**: Warning toast "请选择收货地址", order not created
- **Priority**: P0

### TC-021: Coupon Application
- **Module**: Orders
- **Description**: Coupon can be applied during checkout
- **Preconditions**: User has unused coupons
- **Steps**:
  1. Navigate to `/h5/checkout`
  2. Click coupon section
  3. Select a coupon
  4. Observe total update
- **Expected Result**: Discount reflected in final amount
- **Priority**: P2

---

## Orders Module

### TC-022: Order List
- **Module**: Orders
- **Description**: View all user orders
- **Preconditions**: User logged in, has orders
- **Steps**:
  1. Navigate to `/h5/orders`
- **Expected Result**: Orders displayed with status, amount, date
- **Priority**: P0

### TC-023: Order Detail
- **Module**: Orders
- **Description**: View order details
- **Preconditions**: User logged in, has orders
- **Steps**:
  1. Navigate to `/h5/orders`
  2. Click on an order
- **Expected Result**: Order items, status, shipping info, amount displayed
- **Priority**: P0

### TC-024: Cancel Order
- **Module**: Orders
- **Description**: Cancel a pending order
- **Preconditions**: User has a pending order
- **Steps**:
  1. Navigate to order detail
  2. Click "Cancel Order"
- **Expected Result**: Order status updated to cancelled
- **Priority**: P1

### TC-025: Confirm Receipt
- **Module**: Orders
- **Description**: Confirm order has been received
- **Preconditions**: User has a shipped order
- **Steps**:
  1. Navigate to order detail
  2. Click "确认收货"
- **Expected Result**: Order status updated to delivered
- **Priority**: P1

---

## User Module

### TC-026: User Profile
- **Module**: User
- **Description**: View user profile page
- **Preconditions**: User logged in
- **Steps**:
  1. Click "我的" tab
- **Expected Result**: User info, order shortcuts, feature links displayed
- **Priority**: P0

### TC-027: Manage Addresses
- **Module**: User
- **Description**: Create, edit, delete shipping addresses
- **Preconditions**: User logged in
- **Steps**:
  1. Navigate to `/h5/addresses`
  2. Add new address
  3. Edit existing address
  4. Delete address
- **Expected Result**: Address list updates correctly
- **Priority**: P1

### TC-028: My Coupons
- **Module**: User
- **Description**: View user's coupons
- **Preconditions**: User logged in, has claimed coupons
- **Steps**:
  1. Navigate to `/h5/coupons`
- **Expected Result**: User's coupons displayed
- **Priority**: P2

### TC-029: Favorites List
- **Module**: User
- **Description**: View favorited products
- **Preconditions**: User logged in, has favorited products
- **Steps**:
  1. Navigate to `/h5/favorites`
- **Expected Result**: Favorited products displayed as product cards
- **Priority**: P1

---

## Aftersale Module

### TC-030: Apply Aftersale
- **Module**: Aftersale
- **Description**: Submit refund/return request
- **Preconditions**: User has a delivered order
- **Steps**:
  1. Navigate to order detail
  2. Click "申请售后"
  3. Select type (仅退款/退货退款)
  4. Enter amount and reason
  5. Submit
- **Expected Result**: Aftersale request created
- **Priority**: P1

### TC-031: Aftersale List
- **Module**: Aftersale
- **Description**: View aftersale requests
- **Preconditions**: User has aftersale requests
- **Steps**:
  1. Navigate to `/h5/aftersale`
- **Expected Result**: Aftersale requests displayed with status
- **Priority**: P2

---

## UI/Navigation Module

### TC-032: TabBar Navigation
- **Module**: Navigation
- **Description**: Bottom tab bar navigates between main sections
- **Preconditions**: None
- **Steps**:
  1. Navigate to `/h5`
  2. Click each tab (首页, 分类, 购物车, 我的)
- **Expected Result**: Each click navigates to corresponding route, active tab highlighted
- **Priority**: P0

### TC-033: TabBar Visibility
- **Module**: Navigation
- **Description**: TabBar only shows on main pages
- **Preconditions**: None
- **Steps**:
  1. Navigate to `/h5` (should show TabBar)
  2. Navigate to `/h5/login` (should hide TabBar)
  3. Navigate to `/h5/checkout` (should hide TabBar)
- **Expected Result**: TabBar visible only on home, products, cart, user pages
- **Priority**: P1

### TC-034: Mobile Viewport
- **Module**: UI
- **Description**: Page renders correctly on mobile viewport
- **Preconditions**: Browser with mobile emulation
- **Steps**:
  1. Open `/h5` with 375px width viewport
  2. Verify no horizontal scroll
  3. Verify touch interactions work
- **Expected Result**: Page fits mobile screen, no overflow, touch-friendly
- **Priority**: P0

---

## Messages Module

### TC-035: View Messages
- **Module**: Messages
- **Description**: View system messages
- **Preconditions**: User logged in, has messages
- **Steps**:
  1. Navigate to `/h5/messages`
- **Expected Result**: Messages displayed with read/unread status
- **Priority**: P2

---

## Settings Module

### TC-036: Settings Page
- **Module**: Settings
- **Description**: Access settings and logout
- **Preconditions**: User logged in
- **Steps**:
  1. Navigate to `/h5/settings`
  2. Verify logout option available
- **Expected Result**: Settings page displayed with logout option
- **Priority**: P1

---

## API Endpoint Coverage

| Endpoint | Test Case | Priority |
|----------|-----------|----------|
| GET `/api/products/` | TC-007, TC-010 | P0 |
| GET `/api/products/{id}/` | TC-008 | P0 |
| GET `/api/products/categories/` | TC-009 | P1 |
| GET `/api/products/favors/` | TC-029 | P1 |
| POST `/api/products/favor/toggle/` | TC-011 | P1 |
| GET `/api/cart/items/` | TC-014 | P0 |
| POST `/api/cart/add/` | TC-013 | P0 |
| POST `/api/cart/update/` | TC-015 | P0 |
| POST `/api/cart/remove/` | TC-016 | P1 |
| GET `/api/cart/count/` | TC-013 | P0 |
| POST `/api/orders/preview/` | TC-019 | P0 |
| POST `/api/orders/create/` | TC-018 | P0 |
| GET `/api/orders/` | TC-022 | P0 |
| GET `/api/orders/{id}/` | TC-023 | P0 |
| POST `/api/orders/{id}/cancel/` | TC-024 | P1 |
| POST `/api/orders/{id}/confirm/` | TC-025 | P1 |
| POST `/api/auth/login/` | TC-001 | P0 |
| POST `/api/auth/sms/send/` | TC-002 | P0 |
| POST `/api/auth/sms/login/` | TC-002 | P0 |
| GET `/api/auth/check-session/` | TC-004 | P0 |
| POST `/api/auth/logout/` | TC-005 | P1 |
| GET `/api/auth/csrf/` | TC-006 | P0 |
| POST `/api/users/create/` | TC-003 | P0 |
| GET `/api/users/addresses/` | TC-027 | P1 |
| POST `/api/users/address/create/` | TC-027 | P1 |
| GET `/api/coupons/` | TC-021 | P2 |
| GET `/api/coupons/my/` | TC-028 | P2 |
| POST `/api/aftersale/apply/` | TC-030 | P1 |
| GET `/api/aftersale/list/` | TC-031 | P2 |
| GET `/api/display/slides/` | TC-007 | P0 |
| GET `/api/display/quick-nav/` | TC-007 | P1 |
| GET `/api/interaction/messages/` | TC-035 | P2 |
