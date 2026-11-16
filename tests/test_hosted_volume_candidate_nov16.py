"""In-memory lexical checks only: no real mount, database, backup or server."""
import unittest

from django_runtime.hosted_volume_candidate_nov16 import MOUNT, validate_proposal


class HostedVolumeCandidateTest(unittest.TestCase):
    def test_staging_proposals_and_ambiguous_paths(self):
        a = "00000000-0000-4000-8000-000000000001"
        b = "00000000-0000-4000-8000-000000000002"
        operation = "00000000-0000-4000-8000-000000000003"

        def proposal(company):
            return dict(mount=MOUNT, company_id=company,
                        attachments=f"{MOUNT}/companies/{company}/attachments",
                        restore_id=operation,
                        restore=f"{MOUNT}/restore/{operation}/companies/{company}/attachments")

        first, second = proposal(a), proposal(b)
        self.assertNotEqual(validate_proposal(**first).attachments,
                            validate_proposal(**second).attachments)
        self.assertNotEqual(validate_proposal(**first).restore,
                            validate_proposal(**second).restore)
        for mutation in (
            {"mount": "/tmp/lajur-staging"},
            {"mount": MOUNT + "/"},
            {"attachments": f"{MOUNT}/../tmp/attachments"},
            {"attachments": second["attachments"]},
            {"restore": first["attachments"]},
            {"restore": second["restore"]},
            {"restore": f"{MOUNT}/restore/latest"},
            {"restore_id": ""},
            {"company_id": "{" + a + "}"},
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_proposal(**(first | mutation))
