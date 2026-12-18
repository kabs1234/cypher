import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('annotations', '0002_generation_job'),
        ('catalog', '0004_split_annotation_status'),
    ]

    operations = [
        migrations.AddField(
            model_name='generationjob',
            name='step',
            field=models.CharField(choices=[('full', 'Full'), ('translation', 'Translation'), ('breakdown', 'Breakdown')], default='full', max_length=12),
        ),
        migrations.CreateModel(
            name='LineTranslation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('line_index', models.PositiveIntegerField()),
                ('text', models.TextField()),
                ('track', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='line_translations', to='catalog.track')),
            ],
            options={
                'ordering': ['track', 'line_index'],
                'constraints': [models.UniqueConstraint(fields=('track', 'line_index'), name='unique_line_translation')],
            },
        ),
        migrations.CreateModel(
            name='Passage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('first_line', models.PositiveIntegerField()),
                ('last_line', models.PositiveIntegerField()),
                ('seconds', models.PositiveIntegerField()),
                ('first_line_text', models.CharField(max_length=40)),
                ('wordplay', models.TextField(blank=True)),
                ('meaning', models.TextField()),
                ('interpretation', models.TextField(blank=True)),
                ('track', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='passages', to='catalog.track')),
            ],
            options={
                'ordering': ['track', 'first_line'],
                'constraints': [models.CheckConstraint(condition=models.Q(('first_line__lte', models.F('last_line'))), name='passage_first_not_after_last')],
            },
        ),
        migrations.CreateModel(
            name='Phrase',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('line_index', models.PositiveIntegerField()),
                ('seconds', models.PositiveIntegerField()),
                ('original', models.CharField(max_length=120)),
                ('translated', models.CharField(blank=True, max_length=200)),
                ('note', models.CharField(blank=True, max_length=300)),
                ('origin', models.CharField(choices=[('translation', 'Translation'), ('breakdown', 'Breakdown')], max_length=12)),
                ('term', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='phrases', to='catalog.term')),
                ('track', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='phrases', to='catalog.track')),
            ],
            options={
                'ordering': ['track', 'line_index', 'id'],
                'constraints': [models.UniqueConstraint(fields=('track', 'line_index', 'original', 'origin'), name='unique_phrase_per_line_origin')],
            },
        ),
    ]
