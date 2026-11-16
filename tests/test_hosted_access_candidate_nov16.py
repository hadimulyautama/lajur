"""Pure synthetic policy examples: not proof of Django route enforcement."""
from dataclasses import replace
import unittest

from django_runtime.hosted_access_candidate_nov16 import (
    EntitlementSnapshot, MembershipSnapshot, company_allowed, login_allowed,
)


class HostedAccessCandidateTest(unittest.TestCase):
    def test_owner_only_and_membership_refresh_examples(self):
        user = "00000000-0000-4000-8000-000000000001"
        a = "00000000-0000-4000-8000-000000000002"
        b = "00000000-0000-4000-8000-000000000003"
        owner = MembershipSnapshot(user, a, a, "owner", True, True, True)
        viewer_b = MembershipSnapshot(user, b, b, "viewer", True, True, True)
        owner_b = replace(owner, company_id=b, role_company_id=b)
        grant_a = EntitlementSnapshot(a, "lajur", True)
        disabled_b = EntitlementSnapshot(b, "lajur", False)
        self.assertTrue(login_allowed(user, [(owner, grant_a), (viewer_b, disabled_b)]))
        self.assertTrue(company_allowed(user, a, owner, grant_a))
        self.assertFalse(company_allowed(user, b, viewer_b, disabled_b))
        self.assertFalse(company_allowed(user, b, owner, grant_a))
        self.assertFalse(company_allowed(user, b, owner_b, disabled_b))
        self.assertFalse(login_allowed(user, [(owner_b, disabled_b)]))
        self.assertFalse(company_allowed(user, a, owner, None))
        self.assertFalse(company_allowed(user, a, owner, replace(grant_a, company_id=b)))
        self.assertFalse(company_allowed(user, a, owner, replace(grant_a, application="other")))
        self.assertFalse(company_allowed(user, a, owner, replace(grant_a, enabled=False)))
        self.assertFalse(company_allowed(user, a, owner, replace(grant_a, enabled=None)))
        for field, value in (("base_role", "accountant"), ("base_role", "admin"),
                             ("user_active", False), ("membership_active", False),
                             ("company_active", False), ("role_company_id", b)):
            changed = replace(owner, **{field: value})
            with self.subTest(field=field, value=value):
                self.assertFalse(login_allowed(user, [(changed, grant_a)]))
                self.assertFalse(company_allowed(user, a, changed, grant_a))
        self.assertFalse(login_allowed(user, []))
        self.assertFalse(company_allowed("unknown", a, owner, grant_a))
