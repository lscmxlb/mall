"""期初应收/应付由名称升级为往来单位 FK（D18）：先加可空 FK 并按名称回填，再收紧非空、移除名称列。"""
import django.db.models.deletion
from django.db import migrations, models


def link_partners(apps, schema_editor):
    OpeningReceivablePayable = apps.get_model('finance', 'OpeningReceivablePayable')
    BusinessPartner = apps.get_model('partners', 'BusinessPartner')
    NumberRule = apps.get_model('core', 'NumberRule')

    for item in OpeningReceivablePayable.objects.all():
        name = (item.partner_name or '').strip()
        if not name:
            continue
        partner = BusinessPartner.objects.filter(name=name).first()
        if partner is None:
            code = ''
            rule = NumberRule.objects.filter(biz_type='partner', is_active=True).first()
            if rule is not None:
                rule.seq += 1
                rule.save(update_fields=['seq'])
                code = f'{rule.prefix}{str(rule.seq).zfill(rule.seq_length)}'
            partner = BusinessPartner.objects.create(
                name=name,
                code=code or f'BP{OpeningReceivablePayable.objects.count() + 1:06d}',
                type='supplier' if item.direction == 'payable' else 'customer',
            )
        item.partner_id = partner.id
        item.save(update_fields=['partner'])


def unlink_partners(apps, schema_editor):
    OpeningReceivablePayable = apps.get_model('finance', 'OpeningReceivablePayable')
    for item in OpeningReceivablePayable.objects.select_related('partner'):
        item.partner_name = item.partner.name if item.partner else ''
        item.save(update_fields=['partner_name'])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0003_alter_openinginventoryitem_sku'),
        ('partners', '0001_initial'),
        ('core', '0003_seed_partner_number_rule'),
    ]

    operations = [
        migrations.AddField(
            model_name='openingreceivablepayable',
            name='partner',
            field=models.ForeignKey(
                null=True, blank=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='opening_receivable_payables',
                to='partners.businesspartner',
                verbose_name='往来单位',
            ),
        ),
        migrations.RunPython(link_partners, unlink_partners),
        migrations.RemoveField(
            model_name='openingreceivablepayable',
            name='partner_name',
        ),
        migrations.AlterField(
            model_name='openingreceivablepayable',
            name='partner',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='opening_receivable_payables',
                to='partners.businesspartner',
                verbose_name='往来单位',
            ),
        ),
    ]
