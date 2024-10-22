from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import render
from .utils import fen_to_dict
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User
from django.db.models import Q
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse
from django import forms
from django.utils.timezone import now
from django.contrib.sessions.models import Session
from django.utils import timezone
import chess
from django.contrib import messages
from .models import Game, GameRequest, UserGameHistory,Move

@login_required
def home(request):
    # Get the user's ongoing game where they are either player_one or player_two
    current_game = Game.objects.filter(
        (Q(player_one=request.user) | Q(player_two=request.user)), status='in_progress'
    ).first()

    # If there's a game in progress, immediately redirect to the game board
    if current_game:
        return redirect('game_board', game_id=current_game.id)

    # Get active users (logged in) by checking active sessions
    active_sessions = Session.objects.filter(expire_date__gte=timezone.now())
    user_ids = []
    
    for session in active_sessions:
        data = session.get_decoded()
        user_id = data.get('_auth_user_id')
        if user_id and User.objects.filter(id=user_id, is_active=True).exists():
            user_ids.append(user_id)

    # Get available active users, excluding the current user
    available_users = User.objects.filter(id__in=user_ids).exclude(id=request.user.id)

    # Get the user's game history using UserGameHistory model
    user_game_histories = UserGameHistory.objects.filter(user=request.user, is_deleted=False).order_by('-game__date_played')

    # Prepare updated game history details from UserGameHistory model
    updated_games = []
    for user_game_history in user_game_histories:
        game = user_game_history.game
        opponent = game.player_two if game.player_one == request.user else game.player_one
        
        # Simplify outcome to Win, Loss, or Tie
        if game.outcome and game.outcome.startswith(f"{request.user.username}"):
            outcome = "Win"
        elif game.outcome and game.outcome.startswith(f"{opponent.username}"):
            outcome = "Loss"
        else:
            outcome = "Tie" if game.status == 'completed' and not game.outcome else "In Progress"

        # Append the game details with the correct game ID
        updated_games.append({
            'opponent': opponent.username,
            'moves': game.moves,  # Use the correct move count
            'outcome': outcome,
            'date_played': game.date_played.strftime('%Y-%m-%d') if game.date_played else 'N/A',
            'notes': user_game_history.notes,  # Include user-specific notes
            'id': game.id  # Use the correct game ID here
        })

    # Get pending game requests
    pending_requests = GameRequest.objects.filter(challenged=request.user, status='pending')

    return render(request, 'new_game.html', {
        'available_users': available_users,  # Use the filtered active users
        'previous_games': updated_games,  # Pass the updated game list
        'pending_requests': pending_requests
    })

def history(request):
    return render(request, 'history.html')

def rules(request):
    return render(request, 'rules.html')

def about(request):
    return render(request, 'about.html')

def history(request):
    return render(request, 'history.html')

def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'signup.html', {'form': form})

class CustomLoginView(LoginView):
    template_name = 'login.html'

    def dispatch(self, request, *args, **kwargs):
        # Perform login validation and authentication
        response = super().dispatch(request, *args, **kwargs)

        # Check if the user is authenticated
        if request.user.is_authenticated:
            current_game = Game.objects.filter(
                (Q(player_one=request.user) | Q(player_two=request.user)),
                status='in_progress'
            ).first()

            # Redirect to the game board if there's an ongoing game
            if current_game:
                return redirect(reverse('game_board', args=[current_game.id]))

        # If authentication fails, form errors will be automatically passed to the template
        return response

class CustomLogoutView(LogoutView):
    next_page = 'login'



@login_required
def game_board(request, game_id):
    game = get_object_or_404(Game, id=game_id)
    board_dict = fen_to_dict(game.board_fen)
    return render(request, 'chessboard.html', {
        'game': game,
        'board_dict': board_dict,
        'turn': 'White' if game.turn == 'w' else 'Black'
    })


@login_required
def poll_game_requests(request):
    # Check if there are any pending game requests for the user
    pending_requests = GameRequest.objects.filter(challenged=request.user, status='pending')

    # Prepare the list of pending requests
    requests_list = [{'challenger': req.challenger.username, 'id': req.id} for req in pending_requests]

    # Check if there is an ongoing game for the current user
    ongoing_game = Game.objects.filter(
        (Q(player_one=request.user) | Q(player_two=request.user)),
        status='in_progress'  # Ensure the status matches the model definition
    ).first()

    # If a game has started, return the game URL for redirection
    if ongoing_game:
        game_url = reverse('game_board', args=[ongoing_game.id])
        return JsonResponse({'redirect_url': game_url})

    # If no game has started, return the pending requests list
    return JsonResponse({'pending_requests': requests_list})


@login_required
def make_move(request):
    if request.method == 'POST':
        game_id = request.POST.get('game_id')
        move = request.POST.get('move')

        # Fetch the game object
        game = get_object_or_404(Game, id=game_id)

        # Ensure it's the player's turn
        if (game.turn == 'w' and request.user != game.player_one) or (game.turn == 'b' and request.user != game.player_two):
            return JsonResponse({'status': 'error', 'message': 'It\'s not your turn.'})

        # Validate and apply the move (using python-chess library)
        board = chess.Board(game.board_fen)

        try:
            chess_move = chess.Move.from_uci(move)
            if chess_move in board.legal_moves:
                # Log the move in the Move model
                Move.objects.create(
                    game=game,
                    player=request.user,
                    source=move[:2],  # e.g., 'e2'
                    destination=move[2:],  # e.g., 'e4',
                    piece_moved=board.piece_at(chess_move.from_square).symbol() if board.piece_at(chess_move.from_square) else 'unknown'
                )

                # Apply the move to the board
                board.push(chess_move)  # Push the move to the chess board

                # Update the FEN string after the move
                game.board_fen = board.fen()  # Update the FEN string with the new move
                game.moves += 1  # Increment the move count

                # Check for game end conditions (checkmate, stalemate, draw)
                if board.is_checkmate():
                    game.status = 'Completed'
                    # Determine the winner based on whose turn it was (the player who just made the move wins)
                    if game.turn == 'w':  # White was about to move, black checkmated white
                        game.outcome = f"{game.player_one.username} won by checkmate"
                    else:  # Black was about to move, white checkmated black
                        game.outcome = f"{game.player_two.username} won by checkmate"
                elif board.is_stalemate():
                    game.status = 'Completed'
                    game.outcome = 'Game ended in a stalemate'
                elif board.is_insufficient_material():
                    game.status = 'Completed'
                    game.outcome = 'Draw by insufficient material'
                elif board.is_seventyfive_moves():
                    game.status = 'Completed'
                    game.outcome = 'Draw by 75-move rule'
                elif board.is_fivefold_repetition():
                    game.status = 'Completed'
                    game.outcome = 'Draw by fivefold repetition'
                else:
                    # If no end condition is met, toggle the turn
                    game.turn = 'b' if game.turn == 'w' else 'w'

                # Save the game state, including the outcome if the game is completed
                game.date_played = timezone.now()
                game.save()

                # Send the updated board state and outcome (if any) back to the frontend
                return JsonResponse({
                    'status': 'success',
                    'board_dict': fen_to_dict(game.board_fen),
                    'outcome': game.outcome if game.status == 'Completed' else None  # Pass the outcome if game is completed
                })
            else:
                return JsonResponse({'status': 'error', 'message': 'Invalid move.'})
        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'Invalid move format.'})

    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'})

# Form for editing the journal entry
class GameJournalForm(forms.ModelForm):
    class Meta:
        model = Game
        fields = ['journal_entry']  # Assuming you add a journal_entry field to the Game model
        widgets = {
            'journal_entry': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

@login_required
def edit_game(request, game_id):
    game = get_object_or_404(Game, id=game_id)

    # Ensure the current user is one of the players in the game
    if request.user != game.player_one and request.user != game.player_two:
        return redirect('home')

    # Handle form submission
    if request.method == 'POST':
        form = GameJournalForm(request.POST, instance=game)
        if form.is_valid():
            form.save()
            return redirect('home')  # Redirect back to the home page after saving
    else:
        form = GameJournalForm(instance=game)

    # Render the edit game page
    return render(request, 'edit_game.html', {
        'form': form,
        'game': game
    })


@login_required
def delete_game(request, game_id):
    game = Game.objects.filter(id=game_id).first()

    if game is None:
        # If the game has already been deleted, handle this gracefully
        messages.error(request, "The game you're trying to delete doesn't exist.")
        return redirect('home')

    if request.method == 'POST':
        # Delete the game record itself
        game.delete()

        # Remove related game history records for both players
        UserGameHistory.objects.filter(game=game).delete()

        messages.success(request, "Game deleted successfully.")
        return redirect('home')

    return redirect('home')  # Handle non-POST requests


@login_required
def send_challenge(request):
    if request.method == 'POST':
        # Get the opponent's ID from the POST data
        challenged_id = request.POST.get('opponent')
        
        try:
            # Retrieve the challenged user using their ID
            challenged = User.objects.get(id=challenged_id)
            
            # Create a new GameRequest
            GameRequest.objects.create(challenger=request.user, challenged=challenged)
            
            return redirect('home')  # Redirect to home after sending the challenge

        except User.DoesNotExist:
            # Handle the case where the user doesn't exist (for safety)
            messages.error(request, "The selected player does not exist.")
            return redirect('home')
        except Exception as e:
            # Handle any other exceptions
            messages.error(request, f"An error occurred: {str(e)}")
            return redirect('home')

    else:
        return redirect('home')  # Handle GET requests by redirecting to home


@login_required
def accept_challenge(request, challenge_id):
    # Get the game request by ID
    game_request = get_object_or_404(GameRequest, id=challenge_id)

    # Only allow the challenged player to accept the challenge
    if request.user != game_request.challenged:
        return JsonResponse({
            'status': 'error',
            'message': 'Only the challenged player can accept the challenge.'
        })

    # Mark the game request as accepted
    game_request.status = 'accepted'
    game_request.save()

    # Create a new game based on the accepted challenge
    new_game = Game.objects.create(
        player_one=game_request.challenger,
        player_two=game_request.challenged,
        board_fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",  # Initial FEN board state
        status='in_progress',  # Change 'Started' to 'in_progress' to match the Game model's STATUS_CHOICES
        turn='w'  # White starts
    )

    # Create UserGameHistory for both players
    try:
        UserGameHistory.objects.create(user=game_request.challenger, game=new_game)
        UserGameHistory.objects.create(user=game_request.challenged, game=new_game)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Error creating game history: {str(e)}'
        })

    # Redirect URL to game board for both players
    game_url = reverse('game_board', args=[new_game.id])

    # Return JSON response for both players to redirect to the game board
    return JsonResponse({
        'status': 'success',
        'redirect_url': game_url
    })



@login_required
def reject_challenge(request, challenge_id):
    game_request = get_object_or_404(GameRequest, id=challenge_id)
    game_request.status = 'rejected'
    game_request.save()
    return redirect('home')

@login_required
def update_game_state(request, game_id):
    game = get_object_or_404(Game, id=game_id)
    
    # Convert the FEN to a dictionary for frontend rendering
    board_dict = fen_to_dict(game.board_fen)
    
    # Prepare the base data with the board, status, and turn information
    data = {
        'board_dict': board_dict,
        'status': game.status,
        'turn': game.turn,  # Include the current turn ('w' for White, 'b' for Black)
        'outcome': game.outcome if game.status == 'Completed' else None,
        'player_one': game.player_one.username,
        'player_two': game.player_two.username,
        'current_user': request.user.username  # Send the current user's username
    }

    # Check if the game is completed (by checkmate, resignation, or draw)
    if game.status == 'Completed':
        return JsonResponse({
            'status': 'Completed',
            'outcome': game.outcome,  # The final outcome of the game (e.g., who won)
            'board_dict': board_dict,  # The final state of the board
            'player_one': game.player_one.username,
            'player_two': game.player_two.username,
            'current_user': request.user.username  # Send the current user's username
        })
    
    # Check if the game is in a checkmate state and not yet marked completed
    board = chess.Board(game.board_fen)
    if board.is_checkmate():
        game.status = 'Completed'
        if game.turn == 'w':  # White was about to move, black checkmated white
            game.outcome = f"{game.player_two.username} won by checkmate"
        else:  # Black was about to move, white checkmated black
            game.outcome = f"{game.player_one.username} won by checkmate"
        game.save()  # Save the updated game state

        return JsonResponse({
            'status': 'Completed',
            'outcome': game.outcome,  # The final outcome of the game (e.g., who won)
            'board_dict': board_dict,  # The final state of the board
            'player_one': game.player_one.username,
            'player_two': game.player_two.username,
            'current_user': request.user.username  # Send the current user's username
        })

    # If the game is ongoing, return the current game state and turn
    return JsonResponse({
        'status': 'Ongoing',
        'board_dict': board_dict,  # Current state of the board
        'turn': game.turn,  # Whose turn it is ('w' for White, 'b' for Black)
        'player_one': game.player_one.username,
        'player_two': game.player_two.username,
        'current_user': request.user.username  # Send the current user's username
    })




@login_required
@csrf_exempt
def resign_game(request):
    if request.method == 'POST':
        game_id = request.POST.get('game_id')
        game = get_object_or_404(Game, id=game_id)

        # Determine which player resigned and set the outcome accordingly
        if request.user == game.player_one:
            game.outcome = f"{game.player_two.username} won by resignation"
        elif request.user == game.player_two:
            game.outcome = f"{game.player_one.username} won by resignation"
        else:
            return JsonResponse({'status': 'error', 'message': 'You are not a participant of this game'})

        # Mark the game as completed due to resignation
        game.status = 'Completed'
        game.save()

        # Redirect both players to the home page
        return JsonResponse({
            'status': 'success',
            'redirect_url': reverse('home')
        })

    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'})

    

@login_required
def game_history(request):
    # Get the current user's completed games where they were either player_one or player_two
    completed_games = Game.objects.filter(
        (Q(player_one=request.user) | Q(player_two=request.user)), status='Completed'
    ).order_by('-id')  # Order by most recent first

    return render(request, 'game_history.html', {'completed_games': completed_games})

# Function to handle the resignation logic
def handle_resignation(game, resigning_player):
    game.status = 'completed'
    game.outcome = f"{resigning_player.username} resigned, opponent wins"
    game.date_played = now()  # Set the date when the game is completed
    game.save()

    # Update the UserGameHistory for both players
    user_game_histories = UserGameHistory.objects.filter(game=game)
    for history in user_game_histories:
        history.notes = "Game ended by resignation"  # Optionally add more detailed notes
        history.save()

@login_required
def get_active_players(request):
    # Get active sessions (players currently logged in)
    active_sessions = Session.objects.filter(expire_date__gte=timezone.now())
    user_ids = []
    for session in active_sessions:
        data = session.get_decoded()
        user_id = data.get('_auth_user_id')
        if user_id and User.objects.filter(id=user_id, is_active=True).exists():
            user_ids.append(user_id)

    # Get available active users, excluding the current user
    available_users = User.objects.filter(id__in=user_ids).exclude(id=request.user.id)

    # Return the usernames and IDs as JSON
    players_data = [{'id': user.id, 'username': user.username} for user in available_users]
    return JsonResponse({'available_players': players_data})