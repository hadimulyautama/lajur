from django.db import migrations


def constraint_error(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("""CREATE OR REPLACE FUNCTION native_audit_immutable() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Native audit is append-only'
            USING ERRCODE='23514'; END $$""")


class Migration(migrations.Migration):
    dependencies = [("django_runtime", "0003_user_native_user_email_ci_unique")]
    operations = [migrations.RunPython(constraint_error, migrations.RunPython.noop)]
