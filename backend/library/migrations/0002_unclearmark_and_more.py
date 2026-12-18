import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('annotations', '0003_generationjob_step_linetranslation_passage_phrase'),
        ('catalog', '0004_split_annotation_status'),
        ('library', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='UnclearMark',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.RemoveConstraint(
            model_name='collectionitem',
            name='collection_item_has_one_target',
        ),
        migrations.AddField(
            model_name='collectionitem',
            name='phrase',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='annotations.phrase'),
        ),
        migrations.AddConstraint(
            model_name='collectionitem',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('phrase__isnull', True), ('term__isnull', True), ('track__isnull', False)), models.Q(('phrase__isnull', True), ('term__isnull', False), ('track__isnull', True)), models.Q(('phrase__isnull', False), ('term__isnull', True), ('track__isnull', True)), _connector='OR'), name='collection_item_has_one_target'),
        ),
        migrations.AddConstraint(
            model_name='collectionitem',
            constraint=models.UniqueConstraint(condition=models.Q(('phrase__isnull', False)), fields=('collection', 'phrase'), name='unique_phrase_per_collection'),
        ),
        migrations.AddField(
            model_name='unclearmark',
            name='passage',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='unclear_marks', to='annotations.passage'),
        ),
        migrations.AddField(
            model_name='unclearmark',
            name='user',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='unclear_marks', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddConstraint(
            model_name='unclearmark',
            constraint=models.UniqueConstraint(fields=('user', 'passage'), name='unique_unclear_mark'),
        ),
    ]
