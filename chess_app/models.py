from django.db import models
from django.contrib.auth.models import User
from django.utils.timezone import now


class Game(models.Model):
    STATUS_CHOICES = [
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('resigned', 'Resigned'),
    ]
    
    player_one = models.ForeignKey(User, related_name="player_one", on_delete=models.CASCADE)
    player_two = models.ForeignKey(User, related_name="player_two", on_delete=models.CASCADE, null=True, blank=True)
    board_fen = models.TextField(default="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")  # Initial board state
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="in_progress")
    moves = models.IntegerField(default=0)  # Keeps track of total moves in the game
    turn = models.CharField(max_length=10, default="w")  # To track whose turn it is ('w' or 'b')
    outcome = models.CharField(max_length=200, null=True, blank=True)  # To track the game's outcome (win/loss/draw)
    date_played = models.DateTimeField(default=now)  # Field to track when the game started
    journal_entry = models.TextField(null=True, blank=True)  # Field for users to write a journal entry about the game

    def __str__(self):
        return f"Game between {self.player_one.username} and {self.player_two.username}"

    def get_opponent(self, user):
        """Return the opponent of the given user."""
        if self.player_one == user:
            return self.player_two
        elif self.player_two == user:
            return self.player_one
        return None  # In case the user isn't part of this game


class GameRequest(models.Model):
    challenger = models.ForeignKey(User, related_name='challenger', on_delete=models.CASCADE)
    challenged = models.ForeignKey(User, related_name='challenged', on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=[('pending', 'Pending'), ('accepted', 'Accepted'), ('rejected', 'Rejected')], default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.challenger.username} challenged {self.challenged.username}"


class Move(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='game_moves')  # Changed related_name to 'game_moves'
    player = models.ForeignKey(User, on_delete=models.CASCADE)
    source = models.CharField(max_length=5)  # Source square in chess notation (e.g., 'e2')
    destination = models.CharField(max_length=5)  # Destination square (e.g., 'e4')
    piece_moved = models.CharField(max_length=10)  # Piece moved (e.g., 'Knight')
    timestamp = models.DateTimeField(auto_now_add=True)  # When the move was made

    def __str__(self):
        return f"{self.piece_moved} moved from {self.source} to {self.destination}"


class UserGameHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_game_histories')
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    is_deleted = models.BooleanField(default=False)  # Tracks if the game is deleted by the user
    notes = models.TextField(null=True, blank=True)  # Field for each user to take notes about the game

    def __str__(self):
        return f"Game history for {self.user.username} - Game ID: {self.game.id}"
