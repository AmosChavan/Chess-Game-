# signals.py

from django.contrib.auth.signals import user_logged_out
from django.contrib.sessions.models import Session
from django.dispatch import receiver

@receiver(user_logged_out)
def clear_sessions_on_logout(sender, request, user, **kwargs):
    user_sessions = Session.objects.filter(session_key=request.session.session_key)
    user_sessions.delete()
