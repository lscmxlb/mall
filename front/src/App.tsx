import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import H5TabBar from './components/TabBar';
import { I18nProvider, LanguageSwitcher } from './i18n';

// Pages
import Home from './pages/Home';
import Login from './pages/Login';
import Register from './pages/Register';
import ProductList from './pages/ProductList';
import ProductDetail from './pages/ProductDetail';
import Cart from './pages/Cart';
import Checkout from './pages/Checkout';
import Orders from './pages/Orders';
import OrderDetail from './pages/OrderDetail';
import User from './pages/User';
import WaterAccount from './pages/WaterAccount';
import WaterWorkbench from './pages/WaterWorkbench';
import PointsExchange from './pages/PointsExchange';
import CouponShare from './pages/CouponShare';
import Addresses from './pages/Addresses';
import Coupons from './pages/Coupons';
import Favorites from './pages/Favorites';
import AftersaleApply from './pages/AftersaleApply';
import AftersaleList from './pages/AftersaleList';
import Messages from './pages/Messages';
import Settings from './pages/Settings';
import DiyPage from './pages/diy/DiyPage';
import FormPage from './pages/forms/FormPage';

export default function H5App() {
  return (
    <I18nProvider>
      <Router>
        <div className="h5-app">
          <Routes>
            <Route path="/" element={<Navigate to="/h5" replace />} />
            <Route path="/h5" element={<Home />} />
            <Route path="/h5/login" element={<Login />} />
            <Route path="/h5/register" element={<Register />} />
            <Route path="/h5/products" element={<ProductList />} />
            <Route path="/h5/products/:id" element={<ProductDetail />} />
            <Route path="/h5/cart" element={<Cart />} />
            <Route path="/h5/checkout" element={<Checkout />} />
            <Route path="/h5/orders" element={<Orders />} />
            <Route path="/h5/orders/:id" element={<OrderDetail />} />
            <Route path="/h5/user" element={<User />} />
            <Route path="/h5/water" element={<WaterAccount />} />
            <Route path="/h5/water/workbench" element={<WaterWorkbench />} />
            <Route path="/h5/points" element={<PointsExchange />} />
            <Route path="/h5/addresses" element={<Addresses />} />
            <Route path="/h5/coupons" element={<Coupons />} />
            <Route path="/h5/coupons/share/:code" element={<CouponShare />} />
            <Route path="/h5/favorites" element={<Favorites />} />
            <Route path="/h5/aftersale" element={<AftersaleList />} />
            <Route path="/h5/aftersale/apply/:orderId" element={<AftersaleApply />} />
            <Route path="/h5/messages" element={<Messages />} />
            <Route path="/h5/settings" element={<Settings />} />
            <Route path="/h5/history" element={<Favorites />} />
            <Route path="/diy/:pageCode" element={<DiyPage />} />
            <Route path="/h5/forms/:code" element={<FormPage />} />
            <Route path="*" element={<Navigate to="/h5" replace />} />
          </Routes>
          <H5TabBar />
          <LanguageSwitcher />
        </div>
      </Router>
    </I18nProvider>
  );
}
