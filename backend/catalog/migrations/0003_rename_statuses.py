from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

FORWARD_STATUSES = {"draft": "ai_generated", "verified": "reviewed"}
BACKWARD_STATUSES = {new: old for old, new in FORWARD_STATUSES.items()}


def rename_statuses(apps: Apps, mapping: dict[str, str]) -> None:
    Term = apps.get_model("catalog", "Term")
    Album = apps.get_model("catalog", "Album")
    for old, new in mapping.items():
        Term.objects.filter(status=old).update(status=new)
        Album.objects.filter(overview_status=old).update(overview_status=new)


def forward(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    rename_statuses(apps, FORWARD_STATUSES)


def backward(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    rename_statuses(apps, BACKWARD_STATUSES)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_line_references_and_ai_statuses")]

    operations = [migrations.RunPython(forward, backward)]
