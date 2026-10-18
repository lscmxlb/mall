"""H5 表单填写页文案与校验提示模板。"""

FORM_H5_MESSAGES = {
    '共 {count} 个问题': '{count} question(s)',
    '提交表单': 'Submit form',
    '返回商城': 'Back to store',
    '再填一份': 'Fill out another',
    '还有 {count} 项需要检查': '{count} item(s) need attention',
    '请填写{label}': 'Please fill in {label}',
    '{label}不能超过 {count} 个字符': '{label} cannot exceed {count} characters',
    '{label}需为数字': '{label} must be a number',
    '{label}不能小于 {min}': '{label} cannot be less than {min}',
    '{label}不能大于 {max}': '{label} cannot be greater than {max}',
    '{label}格式不正确': '{label} format is invalid',
    '{label}需在 1-5 星之间': '{label} must be between 1 and 5 stars',
    '{label}选项无效': '{label} has an invalid option',
}
