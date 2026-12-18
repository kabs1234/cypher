
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0001_initial'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='track',
            name='unique_track_number_per_album',
        ),
        migrations.AddField(
            model_name='track',
            name='annotation_status',
            field=models.CharField(choices=[('none', 'None'), ('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('failed', 'Failed')], default='none', max_length=10),
        ),
        migrations.AddField(
            model_name='track',
            name='lrclib_id',
            field=models.PositiveIntegerField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='trackreference',
            name='line_index',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='trackreference',
            name='quote',
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AlterField(
            model_name='album',
            name='overview_status',
            field=models.CharField(choices=[('ai_generated', 'AI-generated'), ('reviewed', 'Reviewed')], default='ai_generated', max_length=12),
        ),
        migrations.AlterField(
            model_name='album',
            name='release_year',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='artist',
            name='active_since',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='term',
            name='status',
            field=models.CharField(choices=[('ai_generated', 'AI-generated'), ('reviewed', 'Reviewed')], default='ai_generated', max_length=12),
        ),
        migrations.AlterField(
            model_name='track',
            name='track_number',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddConstraint(
            model_name='track',
            constraint=models.UniqueConstraint(condition=models.Q(('track_number__isnull', False)), fields=('album', 'track_number'), name='unique_track_number_per_album'),
        ),
    ]
