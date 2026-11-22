// M6-1 大宗交易 T1：合同、价格指数/行情、协议价与授信
import { apiClient } from './apiClient';

export const tradeApi = {
  meta: () => apiClient.get('/trade/meta/'),

  contracts: (params?: Record<string, any>) => apiClient.get('/trade/contracts/', params),
  contract: (id: number) => apiClient.get(`/trade/contracts/${id}/`),
  createContract: (data: any) => apiClient.post('/trade/contracts/', data),
  updateContract: (id: number, data: any) => apiClient.patch(`/trade/contracts/${id}/`, data),
  deleteContract: (id: number) => apiClient.delete(`/trade/contracts/${id}/`),
  contractAction: (id: number, action: string) =>
    apiClient.post(`/trade/contracts/${id}/${action}/`),

  addLine: (contractId: number, data: any) =>
    apiClient.post(`/trade/contracts/${contractId}/lines/`, data),
  updateLine: (lineId: number, data: any) => apiClient.patch(`/trade/lines/${lineId}/`, data),
  deleteLine: (lineId: number) => apiClient.delete(`/trade/lines/${lineId}/`),

  prices: (contractId: number, params?: Record<string, any>) =>
    apiClient.get(`/trade/contracts/${contractId}/prices/`, params),
  priceLocks: (contractId: number) =>
    apiClient.get(`/trade/contracts/${contractId}/lock-price/`),
  lockPrice: (contractId: number, data: any) =>
    apiClient.post(`/trade/contracts/${contractId}/lock-price/`, data),

  paymentNodes: (contractId: number) =>
    apiClient.get(`/trade/contracts/${contractId}/payment-nodes/`),
  setPaymentNodes: (contractId: number, rows: any[]) =>
    apiClient.post(`/trade/contracts/${contractId}/payment-nodes/`, { rows }),
  paymentNodeAction: (nodeId: number, action: string) =>
    apiClient.post(`/trade/payment-nodes/${nodeId}/${action}/`),

  deposits: (contractId: number) => apiClient.get(`/trade/contracts/${contractId}/deposits/`),
  createDeposit: (contractId: number, data: any) =>
    apiClient.post(`/trade/contracts/${contractId}/deposits/`, data),
  depositAction: (depositId: number, action: string) =>
    apiClient.post(`/trade/deposits/${depositId}/${action}/`),

  indexes: (params?: Record<string, any>) => apiClient.get('/trade/indexes/', params),
  createIndex: (data: any) => apiClient.post('/trade/indexes/', data),
  updateIndex: (id: number, data: any) => apiClient.patch(`/trade/indexes/${id}/`, data),
  deleteIndex: (id: number) => apiClient.delete(`/trade/indexes/${id}/`),
  quotes: (indexId: number, params?: Record<string, any>) =>
    apiClient.get(`/trade/indexes/${indexId}/quotes/`, params),
  createQuote: (indexId: number, data: any) =>
    apiClient.post(`/trade/indexes/${indexId}/quotes/`, data),
  deleteQuote: (quoteId: number) => apiClient.delete(`/trade/quotes/${quoteId}/delete/`),
  sample: (indexId: number, params: Record<string, any>) =>
    apiClient.get(`/trade/indexes/${indexId}/sample/`, params),

  agreements: (params?: Record<string, any>) => apiClient.get('/trade/agreements/', params),
  createAgreement: (data: any) => apiClient.post('/trade/agreements/', data),
  updateAgreement: (id: number, data: any) => apiClient.patch(`/trade/agreements/${id}/`, data),
  deleteAgreement: (id: number) => apiClient.delete(`/trade/agreements/${id}/`),

  creditLimits: (params?: Record<string, any>) =>
    apiClient.get('/trade/credit-limits/', params),
  setCreditLimit: (data: any) => apiClient.post('/trade/credit-limits/set/', data),
  deleteCreditLimit: (id: number) => apiClient.delete(`/trade/credit-limits/${id}/`),

  // M6-2 提货计划
  deliveryPlans: (params?: Record<string, any>) =>
    apiClient.get('/trade/delivery-plans/', params),
  createDeliveryPlan: (data: any) => apiClient.post('/trade/delivery-plans/', data),
  updateDeliveryPlan: (id: number, data: any) =>
    apiClient.patch(`/trade/delivery-plans/${id}/`, data),
  deleteDeliveryPlan: (id: number) => apiClient.delete(`/trade/delivery-plans/${id}/`),
  deliveryPlanAction: (id: number, action: string) =>
    apiClient.post(`/trade/delivery-plans/${id}/${action}/`),

  // M6-2 提货单
  deliveryOrders: (params?: Record<string, any>) =>
    apiClient.get('/trade/delivery-orders/', params),
  deliveryOrder: (id: number) => apiClient.get(`/trade/delivery-orders/${id}/`),
  createDeliveryOrder: (data: any) => apiClient.post('/trade/delivery-orders/', data),
  updateDeliveryOrder: (id: number, data: any) =>
    apiClient.patch(`/trade/delivery-orders/${id}/`, data),
  deleteDeliveryOrder: (id: number) => apiClient.delete(`/trade/delivery-orders/${id}/`),
  deliveryOrderAction: (id: number, action: string) =>
    apiClient.post(`/trade/delivery-orders/${id}/${action}/`),
  deliveryWeighIn: (id: number, data: any) =>
    apiClient.post(`/trade/delivery-orders/${id}/weigh-in/`, data),
  deliveryWeighOut: (id: number, data: any) =>
    apiClient.post(`/trade/delivery-orders/${id}/weigh-out/`, data),

  // M6-2 车辆 / 司机
  vehicles: (params?: Record<string, any>) => apiClient.get('/trade/vehicles/', params),
  createVehicle: (data: any) => apiClient.post('/trade/vehicles/', data),
  updateVehicle: (id: number, data: any) => apiClient.patch(`/trade/vehicles/${id}/`, data),
  deleteVehicle: (id: number) => apiClient.delete(`/trade/vehicles/${id}/`),
  drivers: (params?: Record<string, any>) => apiClient.get('/trade/drivers/', params),
  createDriver: (data: any) => apiClient.post('/trade/drivers/', data),
  updateDriver: (id: number, data: any) => apiClient.patch(`/trade/drivers/${id}/`, data),
  deleteDriver: (id: number) => apiClient.delete(`/trade/drivers/${id}/`),

  // M6-2 派车单
  transportOrders: (params?: Record<string, any>) =>
    apiClient.get('/trade/transport-orders/', params),
  createTransportOrder: (data: any) => apiClient.post('/trade/transport-orders/', data),
  transportOrderAction: (id: number, action: string) =>
    apiClient.post(`/trade/transport-orders/${id}/${action}/`),

  // M6-2 地磅 / 磅单
  weighDevices: (params?: Record<string, any>) =>
    apiClient.get('/trade/weigh-devices/', params),
  createWeighDevice: (data: any) => apiClient.post('/trade/weigh-devices/', data),
  updateWeighDevice: (id: number, data: any) =>
    apiClient.patch(`/trade/weigh-devices/${id}/`, data),
  deleteWeighDevice: (id: number) => apiClient.delete(`/trade/weigh-devices/${id}/`),
  weighTickets: (params?: Record<string, any>) =>
    apiClient.get('/trade/weigh-tickets/', params),
  createWeighTicket: (data: any) => apiClient.post('/trade/weigh-tickets/', data),
  weighTicketAction: (id: number, action: string) =>
    apiClient.post(`/trade/weigh-tickets/${id}/${action}/`),
};