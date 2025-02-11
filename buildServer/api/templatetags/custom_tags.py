from django import template
from social_django.models import UserSocialAuth

register = template.Library()

@register.filter
def is_authenticated_with_github(user):
    try:
        UserSocialAuth.objects.get(user=user, provider='github')
        return True
    except UserSocialAuth.DoesNotExist:
        return False
