import importlib

from django.db import migrations, models


def suspend_sqlite_guards(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    for child in ["jobattempt", "outboxevent", "localinbox"]:
        for action in ["insert", "update"]:
            schema_editor.execute(f"DROP TRIGGER IF EXISTS job_scope_{child}_{action}")  # noqa: S608 — fixed migration allowlist.
    for table in ["durablejob", "jobattempt", "outboxevent", "localinbox"]:
        schema_editor.execute(f"DROP TRIGGER IF EXISTS job_source_{table}")  # noqa: S608 — fixed migration allowlist.
        schema_editor.execute(f"DROP TRIGGER IF EXISTS job_delete_{table}")  # noqa: S608 — fixed migration allowlist.


def restore_sqlite_guards(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        importlib.import_module("django_runtime.migrations.0007_durable_jobs").job_guards(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("django_runtime", "0008_scoped_api")]
    operations = [
        migrations.RunPython(suspend_sqlite_guards, restore_sqlite_guards),
        migrations.RemoveConstraint(model_name="durablejob", name="job_state_valid"),
        migrations.AddConstraint(
            model_name="durablejob",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    state__in=[
                        "pending",
                        "leased",
                        "retry",
                        "blocked",
                        "waiting_approval",
                        "succeeded",
                        "dead",
                    ]
                ),
                name="job_state_valid",
            ),
        ),
        migrations.RunPython(restore_sqlite_guards, suspend_sqlite_guards),
    ]
