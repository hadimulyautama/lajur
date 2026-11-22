import importlib

from django.db import migrations, models

_guards = importlib.import_module("django_runtime.migrations.0009_waiting_approval")


class Migration(migrations.Migration):
    dependencies = [("django_runtime", "0009_waiting_approval")]
    operations = [
        migrations.RunPython(_guards.suspend_sqlite_guards, _guards.restore_sqlite_guards),
        migrations.RemoveConstraint(model_name="durablejob", name="job_kind_valid"),
        migrations.AddConstraint(
            model_name="durablejob",
            constraint=models.CheckConstraint(
                condition=models.Q(kind__in=["purchase_schedule", "asset_depreciation", "outbox"]),
                name="job_kind_valid",
            ),
        ),
        migrations.RunPython(_guards.restore_sqlite_guards, _guards.suspend_sqlite_guards),
    ]
