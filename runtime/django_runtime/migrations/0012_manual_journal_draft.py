import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):
    dependencies = [('django_runtime', '0011_hostedadminadmission_consolecompanybinding_and_more'),
                    migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name='ManualJournalDraft', fields=[
        ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
        ('date_text', models.CharField(max_length=10, blank=True, default='')),
        ('description', models.CharField(max_length=500, blank=True, default='')),
        ('lines', models.JSONField(default=list)),
        ('revision', models.PositiveIntegerField(default=1)),
        ('updated_at', models.DateTimeField(default=timezone.now)),
        ('company', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='django_runtime.company')),
        ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
    ])]
