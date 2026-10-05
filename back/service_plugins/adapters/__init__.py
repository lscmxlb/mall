"""插件适配器包：各外部服务在此目录一插件一模块。

模块级定义 PluginAdapter 子类并加 @register_plugin 即完成注册；
protocol._ensure_discovered() 会在首次取用时自动导入本包全部模块。
"""
