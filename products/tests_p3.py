"""Phase 3 P3 测试 - 所有P3高级功能"""
from django.test import TestCase
from django.contrib.auth import get_user_model

User = get_user_model()


def _create_user(username='testuser', password='testpass'):
    return User.objects.create_user(username=username, password=password)


# ============================================================
# 一、DIY页面测试 (diy - DiyPage)
# ============================================================
class DiyPageModelTest(TestCase):
    def test_diy_page_creation(self):
        from diy.models import DiyPage
        page = DiyPage.objects.create(
            name='首页V2', page_code='home_v2', page_type='home',
            status='draft', components=[{'type': 'banner', 'props': {}}]
        )
        self.assertEqual(str(page), '首页V2 (home_v2)')
        self.assertEqual(page.status, 'draft')

    def test_diy_page_publish(self):
        from diy.models import DiyPage
        page = DiyPage.objects.create(name='活动页', page_code='activity_01', page_type='activity')
        page.status = 'published'
        page.save()
        self.assertEqual(page.status, 'published')


# ============================================================
# 二、可视化表单测试 (form - FormInput, FormInputData)
# ============================================================
class FormInputModelTest(TestCase):
    def test_form_creation(self):
        from form.models import FormInput
        form = FormInput.objects.create(
            name='意见反馈', form_code='feedback_v1', form_type='feedback',
            fields=[{'name': 'title', 'type': 'text', 'required': True}]
        )
        self.assertEqual(str(form), '意见反馈 (feedback_v1)')
        self.assertEqual(form.submit_count, 0)

    def test_form_submission(self):
        from form.models import FormInput, FormInputData
        user = _create_user()
        form = FormInput.objects.create(name='报名表', form_code='reg_01', form_type='registration')
        sub = FormInputData.objects.create(
            form=form, user=user, data={'name': '张三', 'email': 'test@example.com'}
        )
        self.assertIn(str(sub.id), str(sub))
        self.assertEqual(sub.data['name'], '张三')


# ============================================================
# 三、插件市场测试 (plugins - Plugin)
# ============================================================
class PluginModelTest(TestCase):
    def test_plugin_creation(self):
        from plugins.models import Plugin
        plugin = Plugin.objects.create(
            name='阿里云OSS', plugin_code='aliyun_oss', version='2.0.0',
            plugin_type='storage', status='inactive'
        )
        self.assertIn('aliyun_oss', str(plugin))
        self.assertEqual(plugin.status, 'inactive')

    def test_plugin_lifecycle(self):
        from plugins.models import Plugin
        plugin = Plugin.objects.create(name='微信支付', plugin_code='wxpay', plugin_type='payment')
        plugin.status = 'installed'
        plugin.save()
        self.assertEqual(plugin.status, 'installed')


# ============================================================
# 四、多语言测试 (users - Language, Translation)
# ============================================================
class LanguageModelTest(TestCase):
    def test_language_creation(self):
        from users.models_p3 import Language
        lang = Language.objects.create(code='en-US', name='English')
        self.assertEqual(str(lang), 'English (en-US)')
        self.assertFalse(lang.is_default)

    def test_default_language(self):
        from users.models_p3 import Language
        lang = Language.objects.create(code='zh-CN', name='简体中文', is_default=True)
        self.assertTrue(lang.is_default)


class TranslationModelTest(TestCase):
    def test_translation_creation(self):
        from users.models_p3 import Language, TranslationKey, Translation
        lang = Language.objects.create(code='en-US', name='English')
        key = TranslationKey.objects.create(key='common.welcome', module='common')
        trans = Translation.objects.create(key=key, language=lang, value='Welcome')
        self.assertIn('common.welcome', str(trans))


# ============================================================
# 五、APP导航测试 (appnav - AppTabbar, AppHomeNav, AppCenterNav)
# ============================================================
class AppTabbarModelTest(TestCase):
    def test_tabbar_creation(self):
        from appnav.models import AppTabbar
        tab = AppTabbar.objects.create(
            name='首页', icon='HomeOutlined', target_path='/home', sort_order=1
        )
        self.assertEqual(str(tab), '首页')
        self.assertTrue(tab.is_active)


class AppHomeNavModelTest(TestCase):
    def test_home_nav_creation(self):
        from appnav.models import AppHomeNav
        nav = AppHomeNav.objects.create(
            nav_name='分类', icon='AppstoreOutlined', target_path='/category'
        )
        self.assertEqual(str(nav), '分类')


class AppCenterNavModelTest(TestCase):
    def test_center_nav_creation(self):
        from appnav.models import AppCenterNav
        nav = AppCenterNav.objects.create(
            nav_name='设置', icon='SettingOutlined', target_path='/settings', need_login=True
        )
        self.assertEqual(str(nav), '设置')
        self.assertTrue(nav.need_login)


# ============================================================
# 六、存储驱动测试 (storage - File)
# ============================================================
class FileModelTest(TestCase):
    def test_file_creation(self):
        from storage.models import File
        f = File.objects.create(
            name='test.jpg', original_name='photo.jpg', storage_type='local',
            file_path='/media/test.jpg', file_size=102400, mime_type='image/jpeg'
        )
        self.assertEqual(str(f), 'test.jpg')
        self.assertEqual(f.storage_type, 'local')
