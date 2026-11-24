<template>
  <view class="page">
    <view class="tabs">
      <view
        v-for="tab in tabs"
        :key="tab.key"
        class="tab"
        :class="{ active: activeKey === tab.key }"
        @click="activeKey = tab.key"
      >
        {{ tab.label }}
      </view>
    </view>

    <!-- 团队业绩 -->
    <template v-if="activeKey === 'performance'">
      <view v-if="loadingPerformance" class="loading-tip">加载中...</view>
      <template v-else>
        <view class="summary">
          <view class="summary-item">
            <text class="summary-value">{{ performance?.team_count || 0 }}</text>
            <text class="summary-label">团队人数</text>
          </view>
          <view class="summary-item summary-mid">
            <text class="summary-value">{{ performance?.direct_count || 0 }}</text>
            <text class="summary-label">直属人数</text>
          </view>
          <view class="summary-item">
            <text class="summary-value">¥{{ performance?.commission_month || '0.00' }}</text>
            <text class="summary-label">本月佣金</text>
          </view>
        </view>
        <view class="section">
          <view class="section-head">
            <text>团队成员</text>
            <text class="section-extra">{{ performance?.members.length || 0 }} 人</text>
          </view>
          <view v-if="!performance?.members.length" class="empty-tip">暂无团队成员</view>
          <view v-for="member in performance?.members || []" :key="member.user_id" class="row-line row-pad">
            <view>
              <text>{{ member.name || member.username }} L{{ member.level }}</text>
              <text class="row-sub block">{{ member.has_order ? '已出单' : '未出单' }}</text>
            </view>
            <view class="right">
              <text class="orange">本月 ¥{{ member.commission_month }}</text>
              <text class="row-sub block">累计 ¥{{ member.commission_total }}</text>
            </view>
          </view>
        </view>
      </template>
    </template>

    <!-- 客户拜访 -->
    <template v-if="activeKey === 'customers'">
      <view class="section">
        <view class="section-head"><text>我的客户</text><text class="section-extra">{{ customers.length }} 位</text></view>
        <view v-if="!customers.length" class="empty-tip">暂无客户</view>
        <view v-for="row in customers" :key="row.id" class="row-line row-pad">
          <view>
            <text>{{ row.customer_name || row.customer_phone }}</text>
            <text class="row-sub block">{{ row.customer_phone }} · {{ followText(row.follow_status) }}</text>
            <text v-if="row.next_revisit_time" class="row-sub block">下次回访 {{ row.next_revisit_time }}</text>
          </view>
          <button class="mini-btn" @click="openVisit(row)">拜访</button>
        </view>
      </view>

      <view class="section">
        <view class="section-head"><text>新增客户</text></view>
        <view class="form-row"><text class="form-label">客户名称</text><input v-model="customerForm.customer_name" class="form-input" placeholder="请输入姓名" /></view>
        <view class="form-row"><text class="form-label">手机号</text><input v-model="customerForm.customer_phone" class="form-input" placeholder="请输入手机号" /></view>
        <button class="primary-btn" @click="createCustomer">保存客户</button>
      </view>

      <view v-if="visitTarget" class="section">
        <view class="section-head">
          <text>登记拜访 · {{ visitTarget.customer_name || visitTarget.customer_phone }}</text>
          <text class="section-extra" @click="visitTarget = null">关闭</text>
        </view>
        <view class="form-row">
          <text class="form-label">跟进状态</text>
          <picker :range="followOptions" range-key="label" @change="onFollowPick">
            <view class="form-input">{{ followText(visitForm.follow_status) }}</view>
          </picker>
        </view>
        <view class="form-row"><text class="form-label">下次回访</text><input v-model="visitForm.next_revisit_time" class="form-input" placeholder="YYYY-MM-DD" /></view>
        <button class="primary-btn" @click="submitVisit">保存拜访</button>
      </view>
    </template>

    <!-- 赠品/回收 -->
    <template v-if="activeKey === 'accounts'">
      <view class="section">
        <view class="section-head"><text>赠品/回收记录</text><text class="section-extra">{{ accounts.length }} 条</text></view>
        <view v-if="!accounts.length" class="empty-tip">暂无记录</view>
        <view v-for="row in accounts" :key="row.id" class="row-line row-pad">
          <view>
            <text>{{ row.record_type === 1 ? '赠品支出' : '欠桶回收' }}{{ row.customer_name ? ' · ' + row.customer_name : '' }}</text>
            <text class="row-sub block">{{ row.order_sn || '-' }}</text>
          </view>
          <text>{{ row.record_type === 1 ? (row.bucket_num || 0) + ' 桶' : (row.debt_bucket || 0) + ' 桶' }}</text>
        </view>
      </view>

      <view class="section">
        <view class="section-head"><text>登记记账</text></view>
        <view class="form-row">
          <text class="form-label">类型</text>
          <picker :range="accountModes" range-key="label" @change="onModePick">
            <view class="form-input">{{ accountModeLabel }}</view>
          </picker>
        </view>
        <view class="form-row">
          <text class="form-label">{{ accountMode === 'gift' ? '订单 ID' : '退桶工单 ID' }}</text>
          <input v-model="accountForm.source_id" class="form-input" type="number" placeholder="关联单据 ID" />
        </view>
        <view class="form-row"><text class="form-label">客户名称</text><input v-model="accountForm.customer_name" class="form-input" /></view>
        <view class="form-row">
          <text class="form-label">{{ accountMode === 'gift' ? '送出桶数' : '核减欠桶数' }}</text>
          <input v-model="accountForm.bucket_num" class="form-input" type="number" />
        </view>
        <view class="form-row"><text class="form-label">备注</text><input v-model="accountForm.remark" class="form-input" /></view>
        <button class="primary-btn" @click="submitAccount">保存</button>
      </view>
    </template>

    <!-- 申请 -->
    <template v-if="activeKey === 'apply'">
      <view class="section">
        <view class="section-head"><text>申请类型</text></view>
        <view class="tabs sub-tabs">
          <view
            v-for="item in applyKinds"
            :key="item.key"
            class="tab"
            :class="{ active: applyKind === item.key }"
            @click="selectApplyKind(item.key)"
          >
            {{ item.label }}
          </view>
        </view>
        <template v-if="applyKind === 'spread'">
          <view class="form-row"><text class="form-label">昵称</text><input v-model="applyForm.nickname" class="form-input" /></view>
          <view class="form-row"><text class="form-label">真实姓名</text><input v-model="applyForm.real_name" class="form-input" /></view>
          <view class="form-row"><text class="form-label">联系电话</text><input v-model="applyForm.phone" class="form-input" /></view>
        </template>
        <template v-else-if="applyKind === 'leader'">
          <view class="form-row"><text class="form-label">姓名</text><input v-model="applyForm.name" class="form-input" /></view>
          <view class="form-row"><text class="form-label">联系电话</text><input v-model="applyForm.phone" class="form-input" /></view>
          <view class="form-row"><text class="form-label">负责区域</text><input v-model="applyForm.area" class="form-input" /></view>
        </template>
        <template v-else>
          <view class="form-row"><text class="form-label">网点说明</text><input v-model="applyForm.remark" class="form-input" placeholder="门店地址/联系人" /></view>
        </template>
        <button class="primary-btn" @click="submitApply">提交申请</button>
      </view>

      <view class="section">
        <view class="section-head"><text>我的申请</text></view>
        <view v-if="!applies.length" class="empty-tip">暂无申请记录</view>
        <view v-for="row in applies" :key="row.id" class="row-line row-pad">
          <view>
            <text>{{ row.nickname || row.name || `申请 #${row.id}` }}</text>
            <text class="row-sub block">{{ formatTime(row.created_at) }}</text>
          </view>
          <text :class="row.status === 1 ? 'green' : row.status === 2 ? 'red' : 'orange'">
            {{ applyStatusText(row.status) }}
          </text>
        </view>
      </view>
    </template>

    <!-- 佣金钱包 -->
    <template v-if="activeKey === 'wallet'">
      <view class="summary">
        <view class="summary-item">
          <text class="summary-value">¥{{ summary?.available || '0.00' }}</text>
          <text class="summary-label">可提现</text>
        </view>
        <view class="summary-item summary-mid">
          <text class="summary-value">¥{{ summary?.frozen || '0.00' }}</text>
          <text class="summary-label">冻结中</text>
        </view>
        <view class="summary-item">
          <text class="summary-value">¥{{ summary?.total || '0.00' }}</text>
          <text class="summary-label">累计佣金</text>
        </view>
      </view>

      <view class="section">
        <view class="section-head"><text>申请提现</text></view>
        <view class="form-row"><text class="form-label">金额</text><input v-model="withdrawForm.amount" class="form-input" type="digit" placeholder="请输入金额" /></view>
        <view class="form-row">
          <text class="form-label">方式</text>
          <picker :range="withdrawMethods" range-key="label" @change="onMethodPick">
            <view class="form-input">{{ withdrawMethodLabel }}</view>
          </picker>
        </view>
        <view class="form-row"><text class="form-label">真实姓名</text><input v-model="withdrawForm.real_name" class="form-input" /></view>
        <view v-if="withdrawForm.method === 'bank'" class="form-row"><text class="form-label">银行卡号</text><input v-model="withdrawForm.bank_account" class="form-input" /></view>
        <view v-if="withdrawForm.method === 'alipay'" class="form-row"><text class="form-label">支付宝账号</text><input v-model="withdrawForm.alipay_account" class="form-input" /></view>
        <button class="primary-btn" :disabled="Number(summary?.available || 0) <= 0" @click="submitWithdraw">提交提现</button>
      </view>

      <view class="section">
        <view class="section-head"><text>提现记录</text><text class="section-extra">{{ withdrawals.length }} 条</text></view>
        <view v-if="!withdrawals.length" class="empty-tip">暂无提现记录</view>
        <view v-for="row in withdrawals" :key="row.id" class="row-line row-pad">
          <view>
            <text>¥{{ row.amount }} · {{ row.method_display || row.method }}</text>
            <text class="row-sub block">{{ formatTime(row.created_at) }}</text>
          </view>
          <text :class="row.status === 1 ? 'green' : row.status === 2 ? 'red' : 'orange'">
            {{ withdrawStatusText(row.status) }}
          </text>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app';
import { requireLogin } from '@/store/auth';
import {
  distributionApi,
  type BrokerageSummary, type SalesmanAccount, type SalesmanCustomer,
  type TeamPerformance, type Withdrawal,
} from '@/api/distribution';

const tabs = [
  { key: 'performance', label: '业绩' },
  { key: 'customers', label: '客户' },
  { key: 'accounts', label: '赠品/回收' },
  { key: 'apply', label: '申请' },
  { key: 'wallet', label: '钱包' },
];
const activeKey = ref('performance');

const followOptions = [
  { label: '待跟进', value: 0 }, { label: '跟进中', value: 1 },
  { label: '已成交', value: 2 }, { label: '已流失', value: 3 }, { label: '其他', value: 4 },
];
const applyKinds: { key: 'spread' | 'leader' | 'group'; label: string }[] = [
  { key: 'spread', label: '分销' }, { key: 'leader', label: '团长' }, { key: 'group', label: '网点' },
];
const accountModes = [
  { key: 'gift', label: '赠品支出' }, { key: 'recovery', label: '欠桶回收' },
];
const withdrawMethods = [
  { label: '银行卡', value: 'bank' }, { label: '支付宝', value: 'alipay' }, { label: '微信', value: 'weixin' },
];

const performance = ref<TeamPerformance | null>(null);
const loadingPerformance = ref(false);
const customers = ref<SalesmanCustomer[]>([]);
const accounts = ref<SalesmanAccount[]>([]);
const summary = ref<BrokerageSummary | null>(null);
const withdrawals = ref<Withdrawal[]>([]);
const applies = ref<any[]>([]);
const applyKind = ref<'spread' | 'leader' | 'group'>('spread');
const accountMode = ref<'gift' | 'recovery'>('gift');
const visitTarget = ref<SalesmanCustomer | null>(null);

const customerForm = ref({ customer_name: '', customer_phone: '' });
const visitForm = ref({ follow_status: 0, next_revisit_time: '' });
const accountForm = ref({ source_id: '', customer_name: '', bucket_num: '', remark: '' });
const applyForm = ref({ nickname: '', real_name: '', phone: '', name: '', area: '', remark: '' });
const withdrawForm = ref({
  amount: '', method: 'bank', real_name: '', bank_account: '', alipay_account: '',
});

const accountModeLabel = computed(
  () => accountModes.find((item) => item.key === accountMode.value)?.label || '',
);
const withdrawMethodLabel = computed(
  () => withdrawMethods.find((item) => item.value === withdrawForm.value.method)?.label || '',
);

onShow(() => {
  if (!requireLogin()) return;
  loadAll();
});

onPullDownRefresh(async () => {
  if (requireLogin()) await loadAll();
  uni.stopPullDownRefresh();
});

async function loadAll() {
  loadingPerformance.value = true;
  try {
    const [perf, customerRes, accountRes, sum, withdrawRes] = await Promise.all([
      distributionApi.teamPerformance().catch(() => null),
      distributionApi.salesmanCustomers({ page_size: 100 }).catch(() => ({ results: [] })),
      distributionApi.salesmanAccounts({ page_size: 100 }).catch(() => ({ results: [] })),
      distributionApi.brokerageSummary().catch(() => null),
      distributionApi.withdrawals().catch(() => ({ results: [] })),
    ]);
    performance.value = perf;
    customers.value = customerRes.results || [];
    accounts.value = accountRes.results || [];
    summary.value = sum;
    withdrawals.value = withdrawRes.results || [];
    await loadApplies();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  } finally {
    loadingPerformance.value = false;
  }
}

function followText(value: number) {
  return followOptions.find((item) => item.value === value)?.label || String(value);
}

function applyStatusText(status: number) {
  if (status === 1) return '已通过';
  if (status === 2) return '已驳回';
  return '待审核';
}

function withdrawStatusText(status: number) {
  if (status === 1) return '已通过';
  if (status === 2) return '已拒绝';
  return '待审核';
}

function formatTime(value?: string) {
  return value ? value.replace('T', ' ').slice(0, 16) : '-';
}

function onFollowPick(event: any) {
  visitForm.value.follow_status = followOptions[Number(event.detail.value)]?.value ?? 0;
}

function onModePick(event: any) {
  accountMode.value = accountModes[Number(event.detail.value)]?.key as 'gift' | 'recovery';
}

function onMethodPick(event: any) {
  withdrawForm.value.method = withdrawMethods[Number(event.detail.value)]?.value || 'bank';
}

function selectApplyKind(kind: 'spread' | 'leader' | 'group') {
  applyKind.value = kind;
  loadApplies();
}

function openVisit(row: SalesmanCustomer) {
  visitTarget.value = row;
  visitForm.value = { follow_status: row.follow_status || 0, next_revisit_time: '' };
}

async function createCustomer() {
  if (!customerForm.value.customer_phone) {
    uni.showToast({ title: '请填写手机号', icon: 'none' });
    return;
  }
  try {
    await distributionApi.createSalesmanCustomer({
      ...customerForm.value,
      customer_name: customerForm.value.customer_name || customerForm.value.customer_phone,
      follow_status: 0,
      bind_status: 0,
    });
    customerForm.value = { customer_name: '', customer_phone: '' };
    uni.showToast({ title: '客户已添加', icon: 'success' });
    await loadAll();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  }
}

async function submitVisit() {
  if (!visitTarget.value) return;
  try {
    await distributionApi.visitCustomer(visitTarget.value.id, {
      follow_status: visitForm.value.follow_status,
      next_revisit_time: visitForm.value.next_revisit_time || undefined,
    });
    visitTarget.value = null;
    uni.showToast({ title: '拜访已登记', icon: 'success' });
    await loadAll();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  }
}

async function submitAccount() {
  const sourceId = Number(accountForm.value.source_id);
  const bucket = Number(accountForm.value.bucket_num);
  if (!sourceId || !bucket) {
    uni.showToast({ title: '请填写单据 ID 和桶数', icon: 'none' });
    return;
  }
  try {
    if (accountMode.value === 'gift') {
      await distributionApi.giftAccount({
        order_id: sourceId,
        customer_name: accountForm.value.customer_name,
        bucket_num: bucket,
        remark: accountForm.value.remark,
      });
    } else {
      await distributionApi.recoveryAccount({
        refund_id: sourceId,
        customer_name: accountForm.value.customer_name,
        debt_bucket: bucket,
        remark: accountForm.value.remark,
      });
    }
    accountForm.value = { source_id: '', customer_name: '', bucket_num: '', remark: '' };
    uni.showToast({ title: '已登记', icon: 'success' });
    await loadAll();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  }
}

async function loadApplies() {
  try {
    if (applyKind.value === 'spread') {
      const res = await distributionApi.spreadApplies();
      applies.value = res.results || [];
    } else if (applyKind.value === 'leader') {
      const res = await distributionApi.leaderApplies();
      applies.value = res.results || [];
    } else {
      const res = await distributionApi.groupLeaderApplies();
      applies.value = res.results || [];
    }
  } catch {
    applies.value = [];
  }
}

async function submitApply() {
  try {
    if (applyKind.value === 'spread') {
      await distributionApi.createSpreadApply({
        nickname: applyForm.value.nickname,
        real_name: applyForm.value.real_name,
        phone: applyForm.value.phone,
      });
    } else if (applyKind.value === 'leader') {
      await distributionApi.createLeaderApply({
        name: applyForm.value.name,
        phone: applyForm.value.phone,
        area: applyForm.value.area,
      });
    } else {
      await distributionApi.createGroupLeaderApply({
        apply_type: 1, payload: { remark: applyForm.value.remark },
      });
    }
    uni.showToast({ title: '申请已提交', icon: 'success' });
    await loadApplies();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  }
}

async function submitWithdraw() {
  const amount = Number(withdrawForm.value.amount);
  if (!amount) {
    uni.showToast({ title: '请输入提现金额', icon: 'none' });
    return;
  }
  try {
    await distributionApi.applyWithdrawal({ ...withdrawForm.value, amount });
    withdrawForm.value = {
      amount: '', method: 'bank', real_name: '', bank_account: '', alipay_account: '',
    };
    uni.showToast({ title: '提现申请已提交', icon: 'success' });
    await loadAll();
  } catch (error) {
    uni.showToast({ title: (error as Error).message, icon: 'none' });
  }
}
</script>

<style scoped>
.page {
  padding: 20rpx;
  padding-bottom: 60rpx;
}
.tabs {
  display: flex;
  background: #fff;
  border-radius: 16rpx;
  padding: 8rpx;
  margin-bottom: 16rpx;
}
.sub-tabs {
  margin-bottom: 12rpx;
  background: #f7f8fa;
}
.tab {
  flex: 1;
  text-align: center;
  font-size: 25rpx;
  color: #666;
  padding: 14rpx 0;
  border-radius: 12rpx;
}
.tab.active {
  background: #1677ff;
  color: #fff;
  font-weight: 600;
}
.summary {
  display: flex;
  background: linear-gradient(135deg, #4096ff 0%, #1677ff 100%);
  color: #fff;
  border-radius: 20rpx;
  padding: 32rpx 0;
}
.summary-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.summary-mid {
  border-left: 1rpx solid rgba(255, 255, 255, 0.25);
  border-right: 1rpx solid rgba(255, 255, 255, 0.25);
}
.summary-value {
  font-size: 40rpx;
  font-weight: 700;
}
.summary-label {
  margin-top: 8rpx;
  font-size: 23rpx;
  opacity: 0.85;
}
.loading-tip,
.empty-tip {
  padding: 24rpx 0;
  text-align: center;
  color: #999;
  font-size: 26rpx;
}
.section {
  margin-top: 20rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 29rpx;
  font-weight: 600;
  margin-bottom: 12rpx;
}
.section-extra {
  font-size: 24rpx;
  color: #999;
  font-weight: 400;
}
.row-pad {
  padding: 18rpx 0;
  border-top: 1rpx solid #f2f2f2;
}
.row-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 27rpx;
}
.row-sub {
  display: block;
  margin-top: 4rpx;
  font-size: 23rpx;
  color: #999;
}
.block {
  display: block;
}
.right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.orange {
  color: #fa8c16;
}
.green {
  color: #389e0d;
}
.red {
  color: #cf1322;
}
.form-row {
  display: flex;
  align-items: center;
  padding: 14rpx 0;
  border-bottom: 1rpx solid #f5f5f5;
  font-size: 27rpx;
}
.form-label {
  width: 170rpx;
  color: #666;
}
.form-input {
  flex: 1;
  font-size: 27rpx;
}
.primary-btn {
  margin-top: 20rpx;
  background: #1677ff;
  color: #fff;
  border-radius: 40rpx;
  font-size: 28rpx;
}
.primary-btn[disabled] {
  background: #d9d9d9;
}
.mini-btn {
  margin: 0;
  padding: 0 20rpx;
  height: 52rpx;
  line-height: 52rpx;
  font-size: 22rpx;
  color: #1677ff;
  background: #e6f0ff;
  border-radius: 26rpx;
}
</style>