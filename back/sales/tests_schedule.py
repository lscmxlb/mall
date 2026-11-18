"""M3 遗留第 4 项补强：分期开票计划（C_InvoiceSchedule）。"""
from datetime import timedelta
from decimal import Decimal

from rest_framework.test import APIClient

from accounting.models import Invoice

from . import services
from .models import InvoiceSchedule, SalesOrder
from .tests import DOC_DATE, SalesBase


class InvoiceScheduleServiceTest(SalesBase):
    """开票计划服务层：按比例/按里程碑、到期与待交付、历史留痕。"""

    def _confirmed(self, quantity=Decimal('10')):
        order = self.make_order(lines=self.lines(quantity=quantity))
        services.confirm_order(order, operator=self.admin)
        return order

    def _delivered(self, quantity=None):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order,
            [{'item_id': item.id, 'quantity': quantity or item.quantity}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        return order

    def test_percent_schedule_invoices_in_three_tranches(self):
        order = self._delivered()
        rows = services.set_invoice_schedule(
            order,
            [
                {'planned_date': DOC_DATE, 'percent': '30', 'title': '预付'},
                {'planned_date': DOC_DATE + timedelta(days=15), 'percent': '30', 'title': '到货'},
                {'planned_date': DOC_DATE + timedelta(days=30), 'percent': '40', 'title': '尾款'},
            ],
            operator=self.admin,
        )
        self.assertEqual([row.seq for row in rows], [1, 2, 3])
        self.assertTrue(all(row.status == InvoiceSchedule.Status.PLANNED for row in rows))

        invoice = services.generate_scheduled_invoice(rows[0], operator=self.admin, doc_date=DOC_DATE)
        # 10 件 × 30% = 3 件，单价 90（折后）、税 13%
        self.assertEqual(invoice.lines.get().quantity, Decimal('3.0000'))
        self.assertEqual(invoice.total_amount, Decimal('305.10'))
        rows[0].refresh_from_db()
        self.assertEqual(rows[0].status, InvoiceSchedule.Status.INVOICED)
        self.assertEqual(rows[0].invoiced_invoice_id, invoice.pk)

        # 第 2 期未到期（以订单口径日 2035-09-10 为「当日」）
        with self.assertRaises(ValueError) as ctx:
            services.generate_scheduled_invoice(
                rows[1], operator=self.admin, doc_date=DOC_DATE,
            )
        self.assertIn('未到', str(ctx.exception))

        result = services.generate_due_scheduled_invoices(
            DOC_DATE + timedelta(days=30), operator=self.admin,
        )
        self.assertEqual(result['generated'], 2)
        self.assertEqual(result['pending'], 0)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.INVOICED)
        self.assertEqual(order.items.get().invoiced_quantity, Decimal('10.0000'))
        self.assertEqual(
            Invoice.objects.filter(sales_order=order).count(), 3,
        )

    def test_percent_over_100_rejected(self):
        order = self._delivered()
        with self.assertRaises(ValueError) as ctx:
            services.set_invoice_schedule(
                order,
                [
                    {'planned_date': DOC_DATE, 'percent': '60'},
                    {'planned_date': DOC_DATE, 'percent': '60'},
                ],
                operator=self.admin,
            )
        self.assertIn('100', str(ctx.exception))
        self.assertFalse(order.invoice_schedules.exists())

    def test_milestone_schedule_uses_line_plan(self):
        order = self._delivered()
        item = order.items.get()
        rows = services.set_invoice_schedule(
            order,
            [
                {'planned_date': DOC_DATE, 'title': '首批',
                 'line_plan': [{'item_id': item.id, 'quantity': '4'}]},
            ],
            operator=self.admin,
        )
        self.assertEqual(rows[0].basis, InvoiceSchedule.Basis.MILESTONE)
        invoice = services.generate_scheduled_invoice(rows[0], operator=self.admin, doc_date=DOC_DATE)
        self.assertEqual(invoice.lines.get().quantity, Decimal('4.0000'))
        self.assertEqual(invoice.total_amount, Decimal('406.80'))

    def test_milestone_line_display_names_products(self):
        """台账只带 item_id，展示必须还原成商品名（缺明细时退化到行号）。"""
        order = self._delivered()
        item = order.items.get()
        rows = services.set_invoice_schedule(
            order,
            [{'planned_date': DOC_DATE, 'title': '首批',
              'line_plan': [{'item_id': item.id, 'quantity': '4'}]}],
            operator=self.admin,
        )
        display = services.schedule_line_display(list(order.invoice_schedules.all()))
        self.assertEqual(display[rows[0].id], 'B2B 销售商品 ×4')

        # 明细被换掉/找不到时用「行<id>」兜底，不能抛错
        rows[0].line_plan = [{'item_id': 999999, 'quantity': '2'}]
        rows[0].save(update_fields=['line_plan'])
        stale = InvoiceSchedule.objects.get(pk=rows[0].pk)
        self.assertEqual(
            services.schedule_line_display([stale])[stale.id], '行999999 ×2',
        )
        # 比例行没有里程碑，不进映射
        percent_rows = services.set_invoice_schedule(
            self._confirmed(), [{'planned_date': DOC_DATE, 'percent': '50'}],
            operator=self.admin,
        )
        self.assertNotIn(percent_rows[0].id, services.schedule_line_display([percent_rows[0]]))

    def test_milestone_quantity_beyond_order_line_rejected(self):
        order = self._delivered()
        item = order.items.get()
        with self.assertRaises(ValueError):
            services.set_invoice_schedule(
                order,
                [{'planned_date': DOC_DATE,
                  'line_plan': [{'item_id': item.id, 'quantity': '11'}]}],
                operator=self.admin,
            )

    def test_shortage_marks_row_blocked_and_recovers_after_delivery(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('2')}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        row = services.set_invoice_schedule(
            order, [{'planned_date': DOC_DATE, 'percent': '30'}], operator=self.admin,
        )[0]
        with self.assertRaises(ValueError) as ctx:
            services.generate_scheduled_invoice(row, operator=self.admin, doc_date=DOC_DATE)
        self.assertIn('待交付', str(ctx.exception))
        row.refresh_from_db()
        self.assertEqual(row.status, InvoiceSchedule.Status.BLOCKED)
        self.assertIn('已出库未开票仅', row.note)
        self.assertTrue(row.note.startswith(services.SCHEDULE_BLOCK_PREFIX))

        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('1')}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        invoice = services.generate_scheduled_invoice(row, operator=self.admin, doc_date=DOC_DATE)
        self.assertEqual(invoice.lines.get().quantity, Decimal('3.0000'))
        row.refresh_from_db()
        self.assertEqual(row.status, InvoiceSchedule.Status.INVOICED)
        # 缺口说明是系统写的，出票后要清掉，否则台账一直挂着「待交付」旧文案
        self.assertEqual(row.note, '')

    def test_user_note_survives_invoicing(self):
        """用户自填的备注不能出票时被顺手清掉（只清系统写的待交付文案）。"""
        order = self._delivered()
        row = services.set_invoice_schedule(
            order, [{'planned_date': DOC_DATE, 'percent': '40', 'note': '含质保金说明'}],
            operator=self.admin,
        )[0]
        services.generate_scheduled_invoice(row, operator=self.admin, doc_date=DOC_DATE)
        row.refresh_from_db()
        self.assertEqual(row.status, InvoiceSchedule.Status.INVOICED)
        self.assertEqual(row.note, '含质保金说明')

    def test_generate_due_batches_and_reports(self):
        order = self._delivered()
        services.set_invoice_schedule(
            order,
            [
                {'planned_date': DOC_DATE, 'percent': '50'},
                {'planned_date': DOC_DATE + timedelta(days=3), 'percent': '50'},
            ],
            operator=self.admin,
        )
        first = services.generate_due_scheduled_invoices(DOC_DATE, operator=self.admin)
        self.assertEqual(first['generated'], 1)
        self.assertEqual(first['pending'], 1)
        second = services.generate_due_scheduled_invoices(DOC_DATE, operator=self.admin)
        self.assertEqual(second['generated'], 0, '重复执行不应再出票（幂等）')
        third = services.generate_due_scheduled_invoices(
            DOC_DATE + timedelta(days=3), operator=self.admin,
        )
        self.assertEqual(third['generated'], 1)

    def test_replace_keeps_invoiced_history(self):
        order = self._delivered()
        rows = services.set_invoice_schedule(
            order,
            [
                {'planned_date': DOC_DATE, 'percent': '40'},
                {'planned_date': DOC_DATE + timedelta(days=10), 'percent': '60'},
            ],
            operator=self.admin,
        )
        services.generate_scheduled_invoice(rows[0], operator=self.admin, doc_date=DOC_DATE)
        replaced = services.set_invoice_schedule(
            order, [{'planned_date': DOC_DATE, 'percent': '60'}], operator=self.admin,
        )
        self.assertEqual(len(replaced), 1)
        self.assertEqual(replaced[0].seq, 2, '期次接续留存的历史行')
        self.assertEqual(order.invoice_schedules.count(), 2)
        self.assertEqual(
            order.invoice_schedules.filter(
                status=InvoiceSchedule.Status.INVOICED,
            ).count(), 1,
        )

    def test_skip_open_row_and_cannot_regenerate(self):
        order = self._delivered()
        rows = services.set_invoice_schedule(
            order, [{'planned_date': DOC_DATE, 'percent': '100'}], operator=self.admin,
        )
        services.skip_invoice_schedule(rows[0], operator=self.admin, reason='客户改为一次性开票')
        rows[0].refresh_from_db()
        self.assertEqual(rows[0].status, InvoiceSchedule.Status.SKIPPED)
        with self.assertRaises(ValueError):
            services.generate_scheduled_invoice(rows[0], operator=self.admin, doc_date=DOC_DATE)

    def test_double_generate_rejected(self):
        order = self._delivered()
        row = services.set_invoice_schedule(
            order, [{'planned_date': DOC_DATE, 'percent': '100'}], operator=self.admin,
        )[0]
        services.generate_scheduled_invoice(row, operator=self.admin, doc_date=DOC_DATE)
        with self.assertRaises(ValueError) as ctx:
            services.generate_scheduled_invoice(row, operator=self.admin, doc_date=DOC_DATE)
        self.assertIn('已开票', str(ctx.exception))

    def test_cancelled_order_cannot_edit_schedule(self):
        order = self._confirmed()
        services.cancel_order(order, operator=self.admin)
        with self.assertRaises(ValueError):
            services.set_invoice_schedule(
                order, [{'planned_date': DOC_DATE, 'percent': '50'}], operator=self.admin,
            )

    def test_task_and_beat_registered(self):
        """到期开票挂到租户扇出 beat（任务本体由 scheduling 台账保证幂等）。"""
        from scheduling import celery as scheduling_celery

        from sales.tasks import run_invoice_schedules

        self.assertTrue(callable(run_invoice_schedules))
        beats = scheduling_celery.app.conf.beat_schedule
        entry = beats.get('sales-invoice-schedule-due')
        self.assertIsNotNone(entry, '缺少 sales-invoice-schedule-due beat 条目')
        self.assertEqual(entry['args'], ('sales.tasks.run_invoice_schedules',))


class InvoiceScheduleApiTest(SalesBase):
    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def _order_with_schedule(self, percent='50'):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': item.quantity}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        response = self.client.post(
            f'/api/sales/orders/{order.pk}/invoice-schedule/set/',
            {'rows': [{'planned_date': DOC_DATE.isoformat(), 'percent': percent}]},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content)
        return order, response.json()['results'][0]['id']

    def test_set_list_generate_flow(self):
        order, row_id = self._order_with_schedule()
        listed = self.client.get(f'/api/sales/orders/{order.pk}/invoice-schedule/')
        self.assertEqual(listed.status_code, 200)
        body = listed.json()['results']
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]['status'], 'planned')

        generated = self.client.post(
            f'/api/sales/invoice-schedules/{row_id}/generate/', {'doc_date': DOC_DATE.isoformat()},
            format='json',
        )
        self.assertEqual(generated.status_code, 201, generated.content)
        self.assertTrue(generated.json()['doc_no'].startswith('SI'))

        ledger = self.client.get('/api/sales/invoice-schedules/?status=invoiced')
        self.assertEqual(ledger.status_code, 200)
        self.assertEqual(ledger.json()['count'], 1)
        self.assertEqual(ledger.json()['results'][0]['invoice_no'], generated.json()['doc_no'])

    def test_milestone_line_display_in_ledger_and_summary(self):
        """台账与订单概览都要回 line_plan_display（前端列表不预取订单明细）。"""
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': '5'}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        response = self.client.post(
            f'/api/sales/orders/{order.pk}/invoice-schedule/set/',
            {'rows': [{
                'planned_date': DOC_DATE.isoformat(), 'title': '首批',
                'line_plan': [{'item_id': item.id, 'quantity': '3'}],
            }]},
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.content)
        ledger = self.client.get(f'/api/sales/invoice-schedules/?order={order.pk}')
        self.assertEqual(ledger.status_code, 200)
        self.assertEqual(
            ledger.json()['results'][0]['line_plan_display'], 'B2B 销售商品 ×3',
        )
        summary = self.client.get(f'/api/sales/orders/{order.pk}/invoice-schedule/')
        self.assertEqual(
            summary.json()['results'][0]['line_plan_display'], 'B2B 销售商品 ×3',
        )

    def test_percent_sum_validated_at_api_layer(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        response = self.client.post(
            f'/api/sales/orders/{order.pk}/invoice-schedule/set/',
            {'rows': [
                {'planned_date': DOC_DATE.isoformat(), 'percent': '80'},
                {'planned_date': DOC_DATE.isoformat(), 'percent': '80'},
            ]},
            format='json',
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('100', str(response.content.decode()))

    def test_missing_planned_date_rejected(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        response = self.client.post(
            f'/api/sales/orders/{order.pk}/invoice-schedule/set/',
            {'rows': [{'percent': '50'}]}, format='json',
        )
        self.assertEqual(response.status_code, 400, response.content)

    def test_order_without_schedule_generates_nothing(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        response = self.client.post(f'/api/sales/orders/{order.pk}/invoice-schedule/generate/')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['generated'], 0)

    def test_generate_due_endpoint(self):
        order, _ = self._order_with_schedule(percent='100')
        response = self.client.post(
            '/api/sales/invoice-schedules/generate-due/',
            {'as_of': DOC_DATE.isoformat()}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['generated'], 1)
        self.assertEqual(Invoice.objects.filter(sales_order=order).count(), 1)

    def test_skip_endpoint(self):
        _, row_id = self._order_with_schedule()
        response = self.client.post(
            f'/api/sales/invoice-schedules/{row_id}/skip/', {'reason': '改期'}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['status'], 'skipped')

    def test_requires_permission(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        for method, url in (
            ('get', '/api/sales/invoice-schedules/'),
            ('post', '/api/sales/invoice-schedules/generate-due/'),
        ):
            response = getattr(self.client, method)(url)
            self.assertEqual(response.status_code, 403, f'{method} {url} → {response.status_code}')

    def test_missing_order_returns_404(self):
        response = self.client.get('/api/sales/orders/999999/invoice-schedule/')
        self.assertEqual(response.status_code, 404)
