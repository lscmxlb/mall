import { createBrowserRouter, Navigate, RouterProvider } from 'react-router-dom';
import Login from '../views/Login';
import Dashboard from '../views/Dashboard';
import Users from '../views/Users';
import Roles from '../views/Roles';
import AuditLogs from '../views/AuditLogs';
import AuditLogDetail from '../views/AuditLogDetail';
import PrivateRoute from '../components/routes/PrivateRoute';
// 新增导入
import ArticleList from '../components/management/ArticleList';
import ArticleForm from '../components/management/ArticleForm';
import ArticleDetail from '../components/management/ArticleDetail';
import ProductList from '../components/management/ProductList';
import ProductForm from '../components/management/ProductForm';
import ProductDetail from '../components/management/ProductDetail';
import OrderList from '../components/management/OrderList';
import OrderForm from '../components/management/OrderForm';
import OrderDetail from '../components/management/OrderDetail';
// 批量操作相关导入
import BatchOperations from '../views/batch/BatchOperations';
import BatchOperationDetail from '../views/batch/BatchOperationDetail';
import BatchOperationCreate from '../views/batch/BatchOperationCreate';
// 系统配置相关导入
import SystemConfig from '../views/system/SystemConfig';
import OrgManagement from '../views/system/OrgManagement';
import DeptManagement from '../views/system/DeptManagement';
import StaffScope from '../views/system/StaffScope';
import UomManagement from '../views/system/UomManagement';
import CurrencyManagement from '../views/system/CurrencyManagement';
import Layout from '../components/layout/Layout';

// 新增导入
import ApprovalCenter from '../views/workflow/ApprovalCenter';
import ApprovalProcesses from '../views/workflow/ApprovalProcesses';
import ApprovalNodeManagement from '../components/workflow/ApprovalNodeManagement';
import ApprovalAssignmentManagement from '../components/workflow/ApprovalAssignmentManagement';

// 入驻商管理
import MerchantList from '../views/merchants/MerchantList';
import MerchantDetail from '../views/merchants/MerchantDetail';
import MerchantForm from '../views/merchants/MerchantForm';

// 入驻商工作台（P4-5/D8）
import MerchantRoute from '../components/routes/MerchantRoute';
import MyProducts from '../views/merchant/MyProducts';
import MyOrders from '../views/merchant/MyOrders';
import MySettlements from '../views/merchant/MySettlements';

// 结算与财务
import SettlementList from '../views/settlement/SettlementList';
import SettlementDetail from '../views/settlement/SettlementDetail';
import TransactionList from '../views/settlement/TransactionList';
import CommissionRuleList from '../views/settlement/CommissionRuleList';

// 自媒体渠道（P4-6/D15、P4-7）
import DouyinProducts from '../views/channels/DouyinProducts';
import WechatChannelsProducts from '../views/channels/WechatChannelsProducts';
import XiaohongshuProducts from '../views/channels/XiaohongshuProducts';

// 评价管理
import ReviewList from '../views/reviews/ReviewList';
import ReviewDetail from '../views/reviews/ReviewDetail';

// Phase 1 P0 - 新增
import Cart from '../views/Cart';
import AftersaleList from '../views/AftersaleList';
import AftersaleDetail from '../views/AftersaleDetail';
import AdminUserManagement from '../views/AdminUserManagement';

// Phase 1 P1 - 新增
import BrandManagement from '../views/p1/BrandManagement';
import WarehouseManagement from '../views/p1/WarehouseManagement';
import InOutManagement from '../views/warehouse/InOutManagement';
import InventoryManagement from '../views/warehouse/InventoryManagement';
import MovementManagement from '../views/warehouse/MovementManagement';
import WarehouseMasterData from '../views/warehouse/WarehouseMasterData';
import WarehouseCosting from '../views/warehouse/WarehouseCosting';
import WarehouseReplenish from '../views/warehouse/WarehouseReplenish';
import ExpressManagement from '../views/p1/ExpressManagement';
import NotificationLogs from '../views/p1/NotificationLogs';
import InventoryLogView from '../views/p1/InventoryLogView';
import UserCenter from '../views/p1/UserCenter';
import FavorList from '../views/p1/FavorList';
import TemplateManagement from '../views/p1/TemplateManagement';
import PayRequestLogView from '../views/p1/PayRequestLogView';

// Phase 2 P2 - 新增
import SlideManagement from '../views/p2/SlideManagement';
import NavigationManagement from '../views/p2/NavigationManagement';
import MessageCenter from '../views/p2/MessageCenter';
import TraceSourceView from '../views/p2/TraceSourceView';
import StoreManagement from '../views/p2/StoreManagement';
import WaterTickets from '../views/water/WaterTickets';
import WaterBuckets from '../views/water/WaterBuckets';
import WaterFinance from '../views/water/WaterFinance';
import WaterVerify from '../views/water/WaterVerify';
import WaterLogistics from '../views/water/WaterLogistics';
import WaterRegions from '../views/water/WaterRegions';
import WaterCustomers from '../views/water/WaterCustomers';
import WaterReports from '../views/water/WaterReports';
import WaterReconcile from '../views/water/WaterReconcile';
import WaterPackages from '../views/water/WaterPackages';
import WaterEnterprise from '../views/water/WaterEnterprise';
import WaterPoints from '../views/water/WaterPoints';
import WaterSalesman from '../views/water/WaterSalesman';
import WaterLeader from '../views/water/WaterLeader';
import WaterBankReconcile from '../views/water/WaterBankReconcile';

// Phase 3 P3 - 新增
import DiyPageList from '../views/diy/DiyPageList';
import DiyPageEditor from '../views/diy/DiyPageEditor';
import FormDesigner from '../views/p3/FormDesigner';
import FormEditor from '../views/p3/FormEditor';
import PluginMarket from '../views/p3/PluginMarket';
import LanguageManager from '../views/p3/LanguageManager';
import AppNavConfig from '../views/p3/AppNavConfig';

// Phase 4 P4 - 新增
import CouponManagement from '../views/p4/CouponManagement';
import LinkManagement from '../views/p4/LinkManagement';
import SEOSettings from '../views/p4/SEOSettings';
import ScreeningPriceManagement from '../views/p4/ScreeningPriceManagement';

// Phase 5 P5 - 新增
import StatsDashboard from '../views/p5/StatsDashboard';

// Product Category & Spec Management
import CategoryManagement from '../views/products/CategoryManagement';
import SpecManagement from '../views/products/SpecManagement';

// Phase 2 采购与财务 P2-5 - 新增
import PartnerManagement from '../views/purchase/PartnerManagement';
import PurchaseOrderManagement from '../views/purchase/PurchaseOrderManagement';
import PayableManagement from '../views/finance/PayableManagement';
import AccountManagement from '../views/finance/AccountManagement';
import AcctSchemaManagement from '../views/finance/AcctSchemaManagement';
import PeriodManagement from '../views/finance/PeriodManagement';
import JournalManagement from '../views/finance/JournalManagement';
import InvoiceManagement from '../views/finance/InvoiceManagement';
import LedgerQuery from '../views/finance/LedgerQuery';
import ReceivableManagement from '../views/finance/ReceivableManagement';
import PaymentManagement from '../views/finance/PaymentManagement';
import AllocationManagement from '../views/finance/AllocationManagement';
import BankAccountManagement from '../views/finance/BankAccountManagement';
import BankStatementManagement from '../views/finance/BankStatementManagement';
import CashManagement from '../views/finance/CashManagement';
import TaxManagement from '../views/finance/TaxManagement';
import FinancialReports from '../views/finance/FinancialReports';
import DunningManagement from '../views/finance/DunningManagement';
import BudgetManagement from '../views/finance/BudgetManagement';
import DistributionManagement from '../views/finance/DistributionManagement';
import FundManagement from '../views/finance/FundManagement';
import PolicyManagement from '../views/workflow/PolicyManagement';
import WecomApproval from '../views/workflow/WecomApproval';

// Phase 3 生产 P3-5 - 新增
import BomManagement from '../views/production/BomManagement';
import ProductionOrderManagement from '../views/production/ProductionOrderManagement';
import ProductionPlanning from '../views/production/ProductionPlanning';

// M4 项目与工时费用
import ProjectManagement from '../views/project/ProjectManagement';
import ProjectIssueManagement from '../views/project/ProjectIssueManagement';
import TimeExpenseManagement from '../views/project/TimeExpenseManagement';
import ExpenseTypeManagement from '../views/project/ExpenseTypeManagement';

// M4 资产与折旧
import AssetManagement from '../views/asset/AssetManagement';
import AssetGroupManagement from '../views/asset/AssetGroupManagement';
import DeliveryManagement from '../views/asset/DeliveryManagement';
import DepreciationManagement from '../views/asset/DepreciationManagement';
import RetirementManagement from '../views/asset/RetirementManagement';
import PrintCenter from '../views/print/PrintCenter';
import CrmCenter from '../views/crm/CrmCenter';
import HrCenter from '../views/hr/HrCenter';
import HrAttendanceCenter from '../views/hr/HrAttendanceCenter';
import PerformanceCenter from '../views/performance/PerformanceCenter';
import RequestCenter from '../views/request/RequestCenter';
import KnowledgeCenter from '../views/knowledge/KnowledgeCenter';
import AuctionCenter from '../views/auction/AuctionCenter';
import TrainingCenter from '../views/training/TrainingCenter';
import AlertCenter from '../views/alerts/AlertCenter';
import ImportCenter from '../views/impexp/ImportCenter';

// M3 通用 B2B 采购销售链
import PriceListManagement from '../views/pricing/PriceListManagement';
import DiscountSchemaManagement from '../views/pricing/DiscountSchemaManagement';
import QuickQuote from '../views/pricing/QuickQuote';
import PaymentTermManagement from '../views/finance/PaymentTermManagement';
import RequisitionManagement from '../views/procurement/RequisitionManagement';
import RfqManagement from '../views/procurement/RfqManagement';
import InvoiceMatchPage from '../views/procurement/InvoiceMatchPage';
import InvoiceBatchManagement from '../views/procurement/InvoiceBatchManagement';
import PurchaseReturnManagement from '../views/procurement/PurchaseReturnManagement';
import QuotationManagement from '../views/sales/QuotationManagement';
import SalesOrderManagement from '../views/sales/SalesOrderManagement';
import SalesReturnManagement from '../views/sales/SalesReturnManagement';
import PosCheckout from '../views/sales/PosCheckout';
import PosTerminalManagement from '../views/sales/PosTerminalManagement';
import PosKeyLayoutManagement from '../views/sales/PosKeyLayoutManagement';
import CommissionRuleManagement from '../views/sales/CommissionRuleManagement';
import CommissionRunManagement from '../views/sales/CommissionRunManagement';
import SubscriptionTypeManagement from '../views/sales/SubscriptionTypeManagement';
import SubscriptionManagement from '../views/sales/SubscriptionManagement';
import ServiceLevelPlanManagement from '../views/sales/ServiceLevelPlanManagement';
import CampaignManagement from '../views/sales/CampaignManagement';
import ChannelManagement from '../views/sales/ChannelManagement';
import InvoiceScheduleManagement from '../views/sales/InvoiceScheduleManagement';

// M6-1 大宗交易
import ContractManagement from '../views/trade/ContractManagement';
import PriceIndexManagement from '../views/trade/PriceIndexManagement';
import TradeAgreementManagement from '../views/trade/TradeAgreementManagement';
import TradeCreditLimitManagement from '../views/trade/TradeCreditLimitManagement';
// M6-2 大宗交易 T2
import TradeDeliveryManagement from '../views/trade/DeliveryManagement';
import LogisticsManagement from '../views/trade/LogisticsManagement';
import WeighManagement from '../views/trade/WeighManagement';
// M6-3 大宗交易 T3
import QualityManagement from '../views/trade/QualityManagement';
import SettlementManagement from '../views/trade/SettlementManagement';
import AuctionManagement from '../views/trade/AuctionManagement';
import TradeReports from '../views/trade/TradeReports';

// 平台控制台（D12，独立于租户后台 /platform/*）
import PlatformLogin from '../platform/PlatformLogin';
import PlatformLayout from '../platform/PlatformLayout';
import PlatformDashboard from '../platform/PlatformDashboard';
import PlatformTenants from '../platform/PlatformTenants';
import PlatformDomains from '../platform/PlatformDomains';
import PlatformModules from '../platform/PlatformModules';
import PlatformPlugins from '../platform/PlatformPlugins';
import PlatformSubscriptions from '../platform/PlatformSubscriptions';
import PrivateConsoleRoute from '../platform/PrivateConsoleRoute';
import NotFound from '../views/NotFound';

const router = createBrowserRouter([
  {
    path: '/',
    element: <PrivateRoute><Layout /></PrivateRoute>,
    children: [
      { path: '', element: <Dashboard /> },
      { path: 'users', element: <Users /> },
      { path: 'roles', element: <Roles /> },
      { path: 'settings/org', element: <OrgManagement /> },
      { path: 'settings/dept', element: <DeptManagement /> },
      { path: 'settings/staff', element: <StaffScope /> },
      { path: 'settings/uom', element: <UomManagement /> },
      { path: 'settings/currency', element: <CurrencyManagement /> },
      { path: 'audit-logs', element: <AuditLogs /> },
      { path: 'audit-logs/detail/:id', element: <AuditLogDetail /> },
      // 新增路由
      { path: 'articles', element: <ArticleList /> },
      { path: 'articles/create', element: <ArticleForm /> },
      { path: 'articles/:id', element: <ArticleDetail /> },
      { path: 'articles/:id/edit', element: <ArticleForm /> },
      { path: 'products', element: <ProductList /> },
      { path: 'products/create', element: <ProductForm /> },
      { path: 'products/:id', element: <ProductDetail /> },
      { path: 'products/:id/edit', element: <ProductForm /> },
      { path: 'orders', element: <OrderList /> },
      { path: 'orders/create', element: <OrderForm /> },
      { path: 'orders/:id', element: <OrderDetail /> },
      { path: 'orders/:id/edit', element: <OrderForm /> },
      // 批量操作路由
      { path: 'batch/operations', element: <BatchOperations /> },
      { path: 'batch/operations/create', element: <BatchOperationCreate /> },
      { path: 'batch/operations/:id', element: <BatchOperationDetail /> },
      // 系统配置路由
      { path: 'system/configs', element: <SystemConfig /> },
      // 工作流路由
      { path: 'workflow/approvals', element: <ApprovalCenter /> },
      { path: 'workflow/processes', element: <ApprovalProcesses /> },
      { path: 'workflow/wecom', element: <WecomApproval /> },
      { path: 'workflow/nodes/:flowId', element: <ApprovalNodeManagement /> },
      { path: 'workflow/assignments/:recordId', element: <ApprovalAssignmentManagement /> },
      // 入驻商管理路由
      { path: 'merchants', element: <MerchantList /> },
      { path: 'merchants/create', element: <MerchantForm /> },
      { path: 'merchants/:id', element: <MerchantDetail /> },
      { path: 'merchants/:id/edit', element: <MerchantForm /> },
      // 入驻商工作台路由（P4-5/D8，单数 /merchant/*，区别于平台侧 /merchants）
      { path: 'merchant', element: <Navigate to="/merchant/products" replace /> },
      { path: 'merchant/products', element: <MerchantRoute><MyProducts /></MerchantRoute> },
      { path: 'merchant/orders', element: <MerchantRoute><MyOrders /></MerchantRoute> },
      { path: 'merchant/settlements', element: <MerchantRoute><MySettlements /></MerchantRoute> },
      // 结算与财务路由
      { path: 'settlement', element: <SettlementList /> },
      { path: 'settlement/:id', element: <SettlementDetail /> },
      { path: 'settlement/transactions', element: <TransactionList /> },
      { path: 'settlement/commission-rules', element: <CommissionRuleList /> },
      // 自媒体渠道路由（P4-6/D15、P4-7）
      { path: 'channels/douyin', element: <DouyinProducts /> },
      { path: 'channels/wechat-channels', element: <WechatChannelsProducts /> },
      { path: 'channels/xiaohongshu', element: <XiaohongshuProducts /> },
      // 评价管理路由
      { path: 'reviews', element: <ReviewList /> },
      { path: 'reviews/:id', element: <ReviewDetail /> },
      // Phase 1 P0 - 新增路由
      { path: 'cart', element: <Cart /> },
      { path: 'aftersales', element: <AftersaleList /> },
      { path: 'aftersales/:id', element: <AftersaleDetail /> },
      { path: 'admin/users', element: <AdminUserManagement /> },
      // Phase 1 P1 - 新增路由
      { path: 'brands', element: <BrandManagement /> },
      { path: 'warehouses', element: <WarehouseManagement /> },
      // M2 库存单据 / 主数据 / 成本 / 补货
      { path: 'warehouse/inouts', element: <InOutManagement /> },
      { path: 'warehouse/inventories', element: <InventoryManagement /> },
      { path: 'warehouse/movements', element: <MovementManagement /> },
      { path: 'warehouse/masterdata', element: <WarehouseMasterData /> },
      { path: 'warehouse/costing', element: <WarehouseCosting /> },
      { path: 'warehouse/replenish', element: <WarehouseReplenish /> },
      { path: 'express', element: <ExpressManagement /> },
      { path: 'notifications', element: <NotificationLogs /> },
      { path: 'inventory-logs', element: <InventoryLogView /> },
      { path: 'pay-requests', element: <PayRequestLogView /> },
      { path: 'user-center', element: <UserCenter /> },
      { path: 'favors', element: <FavorList /> },
      { path: 'templates', element: <TemplateManagement /> },
      // Phase 2 P2 - 新增路由
      { path: 'slides', element: <SlideManagement /> },
      { path: 'navigation', element: <NavigationManagement /> },
      { path: 'messages', element: <MessageCenter /> },
      { path: 'trace-sources', element: <TraceSourceView /> },
      { path: 'stores', element: <StoreManagement /> },
      // 水业务
      { path: 'water/tickets', element: <WaterTickets /> },
      { path: 'water/buckets', element: <WaterBuckets /> },
      { path: 'water/finance', element: <WaterFinance /> },
      { path: 'water/verify', element: <WaterVerify /> },
      { path: 'water/packages', element: <WaterPackages /> },
      { path: 'water/reconcile', element: <WaterReconcile /> },
      { path: 'water/logistics', element: <WaterLogistics /> },
      { path: 'water/regions', element: <WaterRegions /> },
      { path: 'water/customers', element: <WaterCustomers /> },
      { path: 'water/reports', element: <WaterReports /> },
      { path: 'water/enterprise', element: <WaterEnterprise /> },
      { path: 'water/points', element: <WaterPoints /> },
      { path: 'water/salesmen', element: <WaterSalesman /> },
      { path: 'water/leaders', element: <WaterLeader /> },
      { path: 'water/bank-reconcile', element: <WaterBankReconcile /> },
      // Phase 3 P3 - 新增路由
      { path: 'diy-pages', element: <DiyPageList /> },
      { path: 'diy-pages/:id/edit', element: <DiyPageEditor /> },
      { path: 'form-designer', element: <FormDesigner /> },
      { path: 'form-designer/create', element: <FormEditor /> },
      { path: 'form-designer/:id/edit', element: <FormEditor /> },
      { path: 'plugin-market', element: <PluginMarket /> },
      { path: 'languages', element: <LanguageManager /> },
      { path: 'app-nav', element: <AppNavConfig /> },
      // Phase 4 P4 - 新增路由
      { path: 'coupons', element: <CouponManagement /> },
      { path: 'links', element: <LinkManagement /> },
      { path: 'seo', element: <SEOSettings /> },
      { path: 'screening-prices', element: <ScreeningPriceManagement /> },
      // Phase 5 P5 - 新增路由
      { path: 'stats', element: <StatsDashboard /> },
      // Product Category & Spec
      { path: 'categories', element: <CategoryManagement /> },
      { path: 'specs', element: <SpecManagement /> },
      // Phase 2 采购与财务 P2-5 - 新增路由
      { path: 'partners', element: <PartnerManagement /> },
      { path: 'purchase/orders', element: <PurchaseOrderManagement /> },
      { path: 'payables', element: <PayableManagement /> },
      { path: 'finance/accounts', element: <AccountManagement /> },
      { path: 'finance/schemas', element: <AcctSchemaManagement /> },
      { path: 'finance/periods', element: <PeriodManagement /> },
      { path: 'finance/journals', element: <JournalManagement /> },
      { path: 'finance/invoices', element: <InvoiceManagement /> },
      { path: 'finance/ledger', element: <LedgerQuery /> },
      { path: 'finance/receivables', element: <ReceivableManagement /> },
      { path: 'finance/payments', element: <PaymentManagement /> },
      { path: 'finance/allocations', element: <AllocationManagement /> },
      { path: 'finance/bank-accounts', element: <BankAccountManagement /> },
      { path: 'finance/bank-statements', element: <BankStatementManagement /> },
      { path: 'finance/cash', element: <CashManagement /> },
      { path: 'finance/taxes', element: <TaxManagement /> },
      { path: 'finance/reports', element: <FinancialReports /> },
      { path: 'finance/dunnings', element: <DunningManagement /> },
      { path: 'finance/budgets', element: <BudgetManagement /> },
      { path: 'finance/distributions', element: <DistributionManagement /> },
      { path: 'finance/funds', element: <FundManagement /> },
      { path: 'workflow/policies', element: <PolicyManagement /> },
      // Phase 3 生产 P3-5 - 新增路由
      { path: 'production/boms', element: <BomManagement /> },
      { path: 'production/orders', element: <ProductionOrderManagement /> },
      { path: 'production/demands', element: <ProductionPlanning /> },
      { path: 'production/forecasts', element: <ProductionPlanning /> },
      { path: 'production/mrp', element: <ProductionPlanning /> },
      { path: 'production/resources', element: <ProductionPlanning /> },
      // M4 项目与工时费用
      { path: 'project/projects', element: <ProjectManagement /> },
      { path: 'project/issues', element: <ProjectIssueManagement /> },
      { path: 'project/time-expenses', element: <TimeExpenseManagement /> },
      { path: 'project/expense-types', element: <ExpenseTypeManagement /> },
      // M4 资产与折旧
      { path: 'asset/assets', element: <AssetManagement /> },
      { path: 'asset/groups', element: <AssetGroupManagement /> },
      { path: 'asset/deliveries', element: <DeliveryManagement /> },
      { path: 'asset/depreciations', element: <DepreciationManagement /> },
      { path: 'asset/retirements', element: <RetirementManagement /> },
      { path: 'print/formats', element: <PrintCenter /> },
      { path: 'print/archives', element: <PrintCenter /> },
      // M4-6 CRM
      { path: 'crm/leads', element: <CrmCenter /> },
      { path: 'crm/opportunities', element: <CrmCenter /> },
      { path: 'crm/activities', element: <CrmCenter /> },
      { path: 'crm/contracts', element: <CrmCenter /> },
      { path: 'crm/stages', element: <CrmCenter /> },
      { path: 'crm/sources', element: <CrmCenter /> },
      { path: 'hr/categories', element: <HrCenter /> },
      { path: 'hr/jobs', element: <HrCenter /> },
      { path: 'hr/assignments', element: <HrCenter /> },
      { path: 'hr/types', element: <HrCenter /> },
      { path: 'hr/payrolls', element: <HrCenter /> },
      { path: 'hr/shifts', element: <HrAttendanceCenter /> },
      { path: 'hr/schedule', element: <HrAttendanceCenter /> },
      { path: 'hr/attendance', element: <HrAttendanceCenter /> },
      { path: 'hr/summary', element: <HrAttendanceCenter /> },
      { path: 'hr/leave', element: <HrAttendanceCenter /> },
      { path: 'hr/overtime', element: <HrAttendanceCenter /> },
      { path: 'hr/tax', element: <HrAttendanceCenter /> },
      // M4-8 服务工单与 SLA
      { path: 'request/tickets', element: <RequestCenter /> },
      { path: 'request/types', element: <RequestCenter /> },
      // M4-9 绩效与 SLA
      { path: 'performance/measures', element: <PerformanceCenter /> },
      { path: 'performance/reports', element: <PerformanceCenter /> },
      { path: 'performance/sla', element: <PerformanceCenter /> },
      // M4-10 知识库
      { path: 'knowledge/entries', element: <KnowledgeCenter /> },
      { path: 'knowledge/categories', element: <KnowledgeCenter /> },
      { path: 'knowledge/config', element: <KnowledgeCenter /> },
      // M4-11 竞价拍卖
      { path: 'auction/topics', element: <AuctionCenter /> },
      { path: 'auction/parties', element: <AuctionCenter /> },
      // M4-12 培训
      { path: 'training/courses', element: <TrainingCenter /> },
      // M4-13 告警
      { path: 'alerts/rules', element: <AlertCenter /> },
      { path: 'alerts/records', element: <AlertCenter /> },
      // M4-14 数据导入导出
      { path: 'impexp/formats', element: <ImportCenter /> },
      { path: 'impexp/runs', element: <ImportCenter /> },
      { path: 'impexp/export', element: <ImportCenter /> },
      // M3 通用 B2B 采购销售链
      { path: 'pricing/lists', element: <PriceListManagement /> },
      { path: 'pricing/discounts', element: <DiscountSchemaManagement /> },
      { path: 'pricing/quote', element: <QuickQuote /> },
      { path: 'finance/payment-terms', element: <PaymentTermManagement /> },
      { path: 'procurement/requisitions', element: <RequisitionManagement /> },
      { path: 'procurement/rfqs', element: <RfqManagement /> },
      { path: 'procurement/invoice-match', element: <InvoiceMatchPage /> },
      { path: 'procurement/invoice-batches', element: <InvoiceBatchManagement /> },
      { path: 'procurement/returns', element: <PurchaseReturnManagement /> },
      { path: 'sales/quotations', element: <QuotationManagement /> },
      { path: 'sales/orders', element: <SalesOrderManagement /> },
      { path: 'sales/returns', element: <SalesReturnManagement /> },
      { path: 'sales/pos', element: <PosCheckout /> },
      { path: 'sales/pos-terminals', element: <PosTerminalManagement /> },
      { path: 'sales/pos-keys', element: <PosKeyLayoutManagement /> },
      { path: 'sales/commission-rules', element: <CommissionRuleManagement /> },
      { path: 'sales/commission-runs', element: <CommissionRunManagement /> },
      { path: 'sales/subscription-types', element: <SubscriptionTypeManagement /> },
      { path: 'sales/service-level-plans', element: <ServiceLevelPlanManagement /> },
      { path: 'sales/subscriptions', element: <SubscriptionManagement /> },
      { path: 'sales/campaigns', element: <CampaignManagement /> },
      { path: 'sales/channels', element: <ChannelManagement /> },
      { path: 'sales/invoice-schedules', element: <InvoiceScheduleManagement /> },
      // M6-1 大宗交易
      { path: 'trade/contracts', element: <ContractManagement /> },
      { path: 'trade/indexes', element: <PriceIndexManagement /> },
      { path: 'trade/agreements', element: <TradeAgreementManagement /> },
      { path: 'trade/credit-limits', element: <TradeCreditLimitManagement /> },
      // M6-2 大宗交易 T2
      { path: 'trade/deliveries', element: <TradeDeliveryManagement /> },
      { path: 'trade/logistics', element: <LogisticsManagement /> },
      { path: 'trade/weigh', element: <WeighManagement /> },
      // M6-3 大宗交易 T3
      { path: 'trade/quality', element: <QualityManagement /> },
      { path: 'trade/settlements', element: <SettlementManagement /> },
      { path: 'trade/adjustments', element: <SettlementManagement defaultTab="adjustments" /> },
      { path: 'trade/auctions', element: <AuctionManagement /> },
      // M6-5 大宗经营报表
      { path: 'trade/reports', element: <TradeReports /> },
      // BUG-008：未注册路径要有兜底页，不能再露出 React Router 原始报错或白屏
      { path: '*', element: <NotFound /> },
    ],
  },
  { path: '/login', element: <Login /> },
  {
    path: '/platform/login',
    element: <PlatformLogin />,
  },
  {
    path: '/platform',
    element: (
      <PrivateConsoleRoute>
        <PlatformLayout />
      </PrivateConsoleRoute>
    ),
    children: [
      { index: true, element: <Navigate to="/platform/dashboard" replace /> },
      { path: 'dashboard', element: <PlatformDashboard /> },
      { path: 'tenants', element: <PlatformTenants /> },
      { path: 'domains', element: <PlatformDomains /> },
      { path: 'modules', element: <PlatformModules /> },
      { path: 'plugins', element: <PlatformPlugins /> },
      { path: 'subscriptions', element: <PlatformSubscriptions /> },
      { path: '*', element: <NotFound /> },
    ],
  },
], {
  basename: import.meta.env.BASE_URL.replace(/\/+$/, '') || '/',
  future: {
    v7_relativeSplatPath: true,
    v7_fetcherPersist: true,
    v7_normalizeFormMethod: true,
    v7_partialHydration: true,
    v7_skipActionErrorRevalidation: true,
  },
});

export default router;

export function AppRouter() {
  return <RouterProvider router={router} />;
}
