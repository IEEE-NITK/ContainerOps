from django.shortcuts import redirect
from social_django.models import UserSocialAuth

def github_login_required(view_func):
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            try:
                UserSocialAuth.objects.get(user=request.user, provider='github')
                return view_func(request, *args, **kwargs)
            except UserSocialAuth.DoesNotExist:
                return redirect('social:begin', 'github')
        else:
            return redirect('api:login') 
    return _wrapped_view
