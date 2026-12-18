from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import DEFAULT_COLLECTION_NAME, Collection


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_default_collection(sender: type, instance: object, created: bool, **kwargs: object) -> None:
    if created:
        Collection.objects.create(owner=instance, name=DEFAULT_COLLECTION_NAME, is_default=True)
