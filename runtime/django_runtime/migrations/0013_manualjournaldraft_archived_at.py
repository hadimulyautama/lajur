from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('django_runtime', '0012_manual_journal_draft')]
    operations = [
        migrations.AddField(
            model_name='manualjournaldraft',
            name='archived_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
