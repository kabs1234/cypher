from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0004_split_annotation_status'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='track',
            name='annotation_status',
        ),
        migrations.DeleteModel(
            name='TrackReference',
        ),
    ]
