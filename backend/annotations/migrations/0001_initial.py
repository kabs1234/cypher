import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('catalog', '0003_rename_statuses'),
    ]

    operations = [
        migrations.CreateModel(
            name='Lyrics',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('synced_lrc', models.TextField(blank=True)),
                ('plain_text', models.TextField(blank=True)),
                ('is_instrumental', models.BooleanField(default=False)),
                ('fetched_at', models.DateTimeField(auto_now_add=True)),
                ('track', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='lyrics', to='catalog.track')),
            ],
            options={
                'verbose_name_plural': 'lyrics',
            },
        ),
    ]
