from django.apps import AppConfig
from django.apps import AppConfig


class ChessAppConfig(AppConfig):
    name = 'chess_app'

    def ready(self):
        import chess_app.signals  # Import the signals file here


class ChessAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "chess_app"

