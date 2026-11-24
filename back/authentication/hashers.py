"""旧 crmeb 密码兼容。"""

import hashlib

import bcrypt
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


class LegacyBcryptPasswordHasher(BasePasswordHasher):
    """旧 crmeb 后台管理员的 bcrypt 密码兼容。

    django 的 identify_hasher 按 "$" 前的算法名选 hasher，原库裸 "$2y$..." 无法识别，
    因此入库时统一加 "bcrypt_legacy$" 前缀；缺失前缀的历史数据仍按无盐 MD5 处理。
    """

    algorithm = 'bcrypt_legacy'
    prefix = 'bcrypt_legacy$'

    def salt(self):
        return ''

    def encode(self, password, salt=''):
        raise NotImplementedError('legacy bcrypt hashes cannot be generated')

    def decode(self, encoded):
        text = str(encoded or '')
        if not text.startswith(self.prefix):
            raise ValueError('legacy bcrypt password must start with bcrypt_legacy$')
        return {'algorithm': self.algorithm, 'salt': '', 'hash': text[len(self.prefix):]}

    def verify(self, password, encoded):
        digest = self.decode(encoded)['hash']
        return bcrypt.checkpw(force_bytes(password), force_bytes(digest))

    def must_update(self, encoded):
        return True

    def harden_runtime(self, password, encoded):
        digest = self.decode(encoded)['hash']
        bcrypt.checkpw(force_bytes(password), force_bytes(digest))

    def safe_summary(self, encoded):
        return {
            'algorithm': self.algorithm,
            'salt': '',
            'hash': mask_hash(self.decode(encoded)['hash']),
        }