# chess_app/urls.py

from django.urls import path
from .views import (
    signup, CustomLoginView, CustomLogoutView, home, history, rules, about, 
    game_board, poll_game_requests, edit_game, delete_game, send_challenge, accept_challenge, reject_challenge, update_game_state, resign_game, make_move, game_history,
    get_active_players
)

urlpatterns = [
    path('signup/', signup, name='signup'),
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', CustomLogoutView.as_view(), name='logout'),
    path('', home, name='home'),  # Redirect to home page after login
    path('history/', history, name='history'),
    path('rules/', rules, name='rules'),
    path('about/', about, name='about'),
    path('game/<int:game_id>/', game_board, name='game_board'),  # Chessboard view
    path('poll_game_requests/', poll_game_requests, name='poll_game_requests'),
    path('edit_game/<int:game_id>/', edit_game, name='edit_game'),  # Edit game/journal
    path('delete_game/<int:game_id>/', delete_game, name='delete_game'),  # Delete game
    path('send_challenge/', send_challenge, name='send_challenge'),  # Sending challenge
    path('accept_challenge/<int:challenge_id>/', accept_challenge, name='accept_challenge'),  # Accepting challenge
    path('reject_challenge/<int:challenge_id>/', reject_challenge, name='reject_challenge'),  # Rejecting challenge
    path('update_game_state/<int:game_id>/', update_game_state, name='updateGameState'),
    path('resign/', resign_game, name='resign_game'),
    path('move/', make_move, name='make_move'),
    path('game_history/', game_history, name='game_history'),
    path('get_active_players/', get_active_players, name='get_active_players'),
]