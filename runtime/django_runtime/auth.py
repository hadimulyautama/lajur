from __future__ import annotations

import hashlib
import hmac

from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.hashers import BasePasswordHasher, mask_hash
from django.core.exceptions import ValidationError


class PasswordLengthValidator:
    def validate(self, password, user=None):
        if not 12 <= len(password) <= 256:
            raise ValidationError("Kata sandi harus 12–256 karakter.")

    def get_help_text(self):
        return "Kata sandi harus 12–256 karakter."


class LegacyScryptHasher(BasePasswordHasher):
    algorithm = "legacy_scrypt"

    def encode(self, password, salt):
        value = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
        return f"{self.algorithm}${salt}${value}"

    def verify(self, password, encoded):
        try:
            algorithm, salt, value = encoded.split("$")
            if algorithm != self.algorithm or len(password) > 256:
                return False
            expected = self.encode(password, salt)
            return hmac.compare_digest(encoded, expected)
        except (ValueError, TypeError):
            return False

    def safe_summary(self, encoded):
        _, salt, value = encoded.split("$")
        return {"algorithm": self.algorithm, "salt": mask_hash(salt), "hash": mask_hash(value)}

    def must_update(self, encoded):
        return True


class EmailBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        from .models import User

        email = str(kwargs.get("email") or username or "").lower().strip()
        if password is None or len(password) > 256:
            return None
        try:
            user = User.objects.select_for_update().get(email__iexact=email)
        except User.DoesNotExist:
            User().set_password(password)
            return None
        if user.is_active and user.check_password(password):
            return user
        return None

    def get_user(self, user_id):
        from .models import User

        return User.objects.filter(pk=user_id, is_active=True).first()
