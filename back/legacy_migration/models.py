from django.db import models


class LegacyIdMap(models.Model):
    """旧库主键到新库主键的稳定映射，保证迁移可重复执行。"""

    entity = models.CharField(max_length=64, db_index=True, verbose_name='实体类型')
    legacy_id = models.CharField(max_length=64, verbose_name='旧库主键')
    target_id = models.BigIntegerField(verbose_name='新库主键')
    note = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '遗留数据ID映射'
        verbose_name_plural = '遗留数据ID映射'
        ordering = ['entity', 'legacy_id']
        constraints = [
            models.UniqueConstraint(
                fields=['entity', 'legacy_id'], name='uk_legacy_entity_legacy_id',
            ),
            models.UniqueConstraint(
                fields=['entity', 'target_id'], name='uk_legacy_entity_target_id',
            ),
        ]
        indexes = [
            models.Index(fields=['entity', 'target_id'], name='idx_legacy_entity_target'),
        ]

    def __str__(self):
        return f'{self.entity}:{self.legacy_id}->{self.target_id}'