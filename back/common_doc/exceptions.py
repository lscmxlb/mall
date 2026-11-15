"""单据动作错误（spec §10.1：业务校验失败 400 + {code, message, field}）。"""


class DocActionError(Exception):
    def __init__(self, message, code='doc_action_invalid', field=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.field = field

    def as_dict(self):
        payload = {'code': self.code, 'message': self.message}
        if self.field:
            payload['field'] = self.field
        return payload


class InvalidActionError(DocActionError):
    def __init__(self, doc_status, action):
        self.doc_status = doc_status
        self.action = action
        super().__init__(
            f'单据当前状态（{doc_status}）不允许动作 {action}',
            code='doc_action_not_allowed',
            field='doc_status',
        )


class PostingError(DocActionError):
    def __init__(self, message, field=None):
        super().__init__(message, code='posting_failed', field=field)
