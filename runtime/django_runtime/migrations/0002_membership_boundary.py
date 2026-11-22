from django.db import migrations


def enforce_boundary(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("""ALTER TABLE django_runtime_membership
            ADD CONSTRAINT native_membership_role_company_fk FOREIGN KEY(company_id,role_id)
            REFERENCES django_runtime_companyrole(company_id,id) DEFERRABLE INITIALLY IMMEDIATE""")
        schema_editor.execute("""CREATE OR REPLACE FUNCTION native_audit_immutable() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Native audit is append-only'; END $$""")
        schema_editor.execute(
            "CREATE TRIGGER native_audit_no_mutation BEFORE UPDATE OR DELETE ON django_runtime_auditevent FOR EACH ROW EXECUTE FUNCTION native_audit_immutable()"
        )
    else:
        for action in ["INSERT", "UPDATE"]:
            schema_editor.execute(f"""CREATE TRIGGER native_membership_role_{action.lower()} BEFORE {action} ON django_runtime_membership
                WHEN NOT EXISTS(SELECT 1 FROM django_runtime_companyrole r WHERE r.id=NEW.role_id AND r.company_id=NEW.company_id)
                BEGIN SELECT RAISE(ABORT,'Membership role belongs to another company'); END""")  # noqa: S608 — fixed migration action allowlist.
        for action in ["UPDATE", "DELETE"]:
            schema_editor.execute(f"""CREATE TRIGGER native_audit_{action.lower()} BEFORE {action} ON django_runtime_auditevent
                BEGIN SELECT RAISE(ABORT,'Native audit is append-only'); END""")


def remove_boundary(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(
            "ALTER TABLE django_runtime_membership DROP CONSTRAINT native_membership_role_company_fk"
        )
        schema_editor.execute("DROP TRIGGER native_audit_no_mutation ON django_runtime_auditevent")
        schema_editor.execute("DROP FUNCTION native_audit_immutable()")
    else:
        for name in [
            "native_membership_role_insert",
            "native_membership_role_update",
            "native_audit_update",
            "native_audit_delete",
        ]:
            schema_editor.execute(f"DROP TRIGGER IF EXISTS {name}")


class Migration(migrations.Migration):
    dependencies = [("django_runtime", "0001_initial")]
    operations = [migrations.RunPython(enforce_boundary, remove_boundary)]
