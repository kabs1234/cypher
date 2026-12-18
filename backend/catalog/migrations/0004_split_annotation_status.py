from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.models import F


def copy_status_to_breakdown(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Track").objects.update(breakdown_status=F("annotation_status"))


def copy_breakdown_to_status(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Track").objects.update(annotation_status=F("breakdown_status"))


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0003_rename_statuses'),
    ]

    operations = [
        migrations.AddField(
            model_name='track',
            name='breakdown_status',
            field=models.CharField(choices=[('none', 'None'), ('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('failed', 'Failed')], default='none', max_length=10),
        ),
        migrations.AddField(
            model_name='track',
            name='translation_status',
            field=models.CharField(choices=[('none', 'None'), ('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('failed', 'Failed')], default='none', max_length=10),
        ),
        migrations.RunPython(copy_status_to_breakdown, copy_breakdown_to_status),
    ]
