"""旧 crmeb 无盐 MD5 密码兼容。"""

import hashlib

from django.contrib.auth.hashers import BasePasswordHasher, constant_time_compare, mask_hash
from django.utils.encoding import force_bytes


class UnsaltedMD5PasswordHasher(BasePasswordHasher):
    algorithm = 'unsalted_md5'

    def salt(self):
        return ''

    def encode(self, password, salt=''):
        return hashlib.md5(force_bytes(password)).hexdigest()

    def decode(self, encoded):
        text = str(encoded or '')
        if len(text) == 32 and '$' not in text:
            return {'algorithm': self.algorithm, 'salt': '', 'hash': text}
        if len(text) == 37 and text.startswith('md5$$'):
            return {'algorithm': self.algorithm, 'salt': '', 'hash': text[-32:]}
        raise ValueError('unsalted md5 password must be 32 hex chars')

    def verify(self, password, encoded):
        digest = self.decode(encoded)['hash']
        return constant_time_compare(digest, self.encode(password))

    def must_update(self, encoded):
        return True

    def harden_runtime(self, password, encoded):
        pass

    def safe_summary(self, encoded):
        return {
            'algorithm': self.algorithm,
            'salt': '',
            'hash': mask_hash(self.decode(encoded)['hash']),
        }