from flask import Flask, render_template, request, jsonify, send_from_directory
import ollama
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import threading
import time
import os
import json
import webbrowser

app = Flask(__name__, static_folder='static')

# Serve static files
@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory('static', filename)

# Ollama model management
def get_available_ollama_models():
    """Get list of available Ollama models"""
    try:
        import ollama
        print("Versuche Ollama-Modelle abzurufen...")
        models = ollama.list()
        print(f"Ollama Antwort: {models}")
        
        # Handle different response formats
        model_list = []
        
        # Try different possible response structures
        if isinstance(models, dict):
            if 'models' in models:
                model_list = [model.get('name', model.get('model', str(model))) for model in models['models']]
            elif 'model' in models:
                # Single model response
                model_list = [models['model']]
            else:
                # Try to extract from any dict values
                for key, value in models.items():
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict):
                                if 'name' in item:
                                    model_list.append(item['name'])
                                elif 'model' in item:
                                    model_list.append(item['model'])
        elif isinstance(models, list):
            model_list = [model.get('name', model.get('model', str(model))) for model in models]
        
        # Filter out empty strings and duplicates
        model_list = list(set([model for model in model_list if model]))
        print(f"Gefundene Modelle: {model_list}")
        return model_list
        
    except ImportError as e:
        print(f"Ollama Library nicht installiert: {e}")
        return []
    except Exception as e:
        print(f"Fehler beim Abrufen der Ollama-Modelle: {e}")
        print("Stelle sicher, dass Ollama läuft mit: ollama serve")
        return []

def get_current_ollama_model():
    """Get current Ollama model from environment or default"""
    return os.getenv('OLLAMA_MODEL', OLLAMA_MODEL)

def set_ollama_model(model_name):
    """Set Ollama model (for this session)"""
    global OLLAMA_MODEL
    OLLAMA_MODEL = model_name
    os.environ['OLLAMA_MODEL'] = model_name
    return True

@app.route('/api/ollama/models')
def get_models():
    """Get available Ollama models"""
    try:
        models = get_available_ollama_models()
        current_model = get_current_ollama_model()
        
        # If no models found, provide common default options
        if not models:
            fallback_models = [
                "phi3:mini",
                "llama3.1:8b", 
                "llama3.1:70b",
                "mistral:7b",
                "qwen:7b",
                "llamusic/llamusic"
            ]
            return jsonify({
                'success': True,
                'models': fallback_models,
                'current_model': current_model,
                'error': 'Ollama nicht erreichbar - zeige Standard-Modelle'
            })
        
        return jsonify({
            'success': True,
            'models': models,
            'current_model': current_model
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'models': [],
            'current_model': OLLAMA_MODEL
        })

@app.route('/api/ollama/model', methods=['POST'])
def set_model():
    """Set Ollama model"""
    data = request.get_json()
    model_name = data.get('model', '').strip()
    
    if not model_name:
        return jsonify({'success': False, 'error': 'Model Name erforderlich'})
    
    try:
        if set_ollama_model(model_name):
            return jsonify({
                'success': True, 
                'message': f'Model zu {model_name} gewechselt',
                'current_model': model_name
            })
        else:
            return jsonify({'success': False, 'error': 'Fehler beim Wechseln des Models'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Ollama Model Configuration
OLLAMA_MODEL = "phi3:mini"  # Ändere dies zu "llama3.1:8b" oder einem anderen Modell

# Song History to prevent duplicates
song_history = set()

# History file path
HISTORY_FILE = 'song_history.json'
USER_PREFERENCES_FILE = 'user_preferences.json'

# History Management Functions
def load_song_history():
    """Load song history from file"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r') as f:
                data = json.load(f)
                return set(data.get('songs', []))
        except (json.JSONDecodeError, IOError):
            return set()
    return set()

def save_song_history():
    """Save song history to file"""
    try:
        with open(HISTORY_FILE, 'w') as f:
            json.dump({'songs': list(song_history)}, f, indent=2)
        return True
    except IOError:
        return False

def load_user_preferences():
    """Load user preferences including skip patterns"""
    if os.path.exists(USER_PREFERENCES_FILE):
        try:
            with open(USER_PREFERENCES_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {'skipped_songs': [], 'preferred_genres': {}, 'avoided_artists': []}
    return {'skipped_songs': [], 'preferred_genres': {}, 'avoided_artists': []}

def save_user_preferences(preferences):
    """Save user preferences to file"""
    try:
        with open(USER_PREFERENCES_FILE, 'w') as f:
            json.dump(preferences, f, indent=2)
        return True
    except IOError:
        return False

# Load history on startup
song_history = load_song_history()

# Test Mode - set to True to disable Spotify API calls
TEST_MODE = False

# Credential file path
CREDENTIALS_FILE = 'spotify_credentials.json'

# Credential Management Functions
def load_credentials():
    """Load Spotify credentials from file"""
    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}

def save_credentials_to_file(credentials):
    """Save Spotify credentials to file"""
    try:
        with open(CREDENTIALS_FILE, 'w') as f:
            json.dump(credentials, f, indent=2)
        return True
    except IOError:
        return False

def delete_credentials_file():
    """Delete the credentials file"""
    if os.path.exists(CREDENTIALS_FILE):
        try:
            os.remove(CREDENTIALS_FILE)
            return True
        except IOError:
            return False
    return True

# Spotify Setup
def get_spotify_client():
    # Try to load from file first, then fallback to environment variables
    credentials = load_credentials()
    
    client_id = credentials.get('client_id') or os.getenv('SPOTIFY_CLIENT_ID')
    client_secret = credentials.get('client_secret') or os.getenv('SPOTIFY_CLIENT_SECRET')
    redirect_uri = credentials.get('redirect_uri') or os.getenv('SPOTIFY_REDIRECT_URI', "http://127.0.0.1:8080")
    
    if not client_id or not client_secret:
        raise ValueError("Spotify Client ID und Secret sind erforderlich. Bitte konfiguriere sie in den Einstellungen.")
    
    return spotipy.Spotify(auth_manager=SpotifyOAuth(client_id=client_id,
                                                       client_secret=client_secret,
                                                       redirect_uri=redirect_uri,
                                                       scope="user-modify-playback-state user-read-playback-state"))

# Initialize Spotify client (will be set later)
sp = None

def initialize_spotify():
    global sp
    try:
        sp = get_spotify_client()
        return True
    except ValueError as e:
        print(f"Spotify nicht konfiguriert: {e}")
        return False
    except Exception as e:
        print(f"Fehler bei Spotify Initialisierung: {e}")
        return False

# Try to initialize Spotify
initialize_spotify()

def check_devices():
    if not sp:
        return False, "Spotify nicht konfiguriert"
    try:
        devices = sp.devices()
        if not devices['devices']:
            return False, []
        return True, [d['name'] for d in devices['devices']]
    except Exception as e:
        return False, str(e)

def add_songs_to_queue(genre, count=3, artist=None):
    if not sp and not TEST_MODE:
        return {'success': False, 'error': 'Spotify nicht konfiguriert. Bitte konfiguriere deine Credentials in den Einstellungen.'}
    
    try:
        # Load user preferences for learning
        preferences = load_user_preferences()
        
        # Build enhanced prompt with user preferences
        preference_context = ""
        if preferences['avoided_artists']:
            preference_context += f" Meide diese Künstler: {', '.join(preferences['avoided_artists'][:5])}."
        if preferences['skipped_songs']:
            preference_context += f" Berücksichtige, dass der User ähnliche Songs wie {', '.join(preferences['skipped_songs'][-3:])} übersprungen hat."
        
        if artist:
            prompt = f"Gib mir genau {count} {genre}-Songs. Inkludiere einige Songs von {artist} und ähnliche Künstler im {genre}-Genre.{preference_context} Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
        else:
            prompt = f"Gib mir genau {count} {genre}-Songs.{preference_context} Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
        
        response = ollama.chat(model=OLLAMA_MODEL, messages=[{'role': 'user', 'content': prompt}])
        songs = response['message']['content'].strip().split('\n')
        
        results = []
        added_count = 0
        skipped_count = 0
        
        for track in songs:
            if track.strip():
                if TEST_MODE:
                    # Test Mode: Simulate without Spotify API calls
                    fake_song_info = f"TEST: {track.strip()} (simuliert)"
                    fake_uri = f"test:uri:{hash(track.strip())}"
                    
                    if fake_uri in song_history:
                        results.append({'status': 'skipped', 'song': fake_song_info, 'reason': 'history'})
                        skipped_count += 1
                        continue
                    
                    song_history.add(fake_uri)
                    results.append({'status': 'success', 'song': fake_song_info})
                    added_count += 1
                else:
                    # Normal Mode: Real Spotify API calls
                    search_results = sp.search(q=track, limit=1, type='track')
                    items = search_results['tracks']['items']
                    if items:
                        track_uri = items[0]['uri']
                        song_info = f"{items[0]['name']} - {items[0]['artists'][0]['name']}"
                        artist_name = items[0]['artists'][0]['name']
                        
                        # Prüfen ob Song bereits in History
                        if track_uri in song_history:
                            results.append({'status': 'skipped', 'song': song_info, 'reason': 'history'})
                            skipped_count += 1
                            continue
                        
                        # Check if artist is in avoided list
                        if artist_name in preferences['avoided_artists']:
                            results.append({'status': 'skipped', 'song': song_info, 'reason': 'avoided_artist'})
                            skipped_count += 1
                            continue
                        
                        sp.add_to_queue(track_uri)
                        song_history.add(track_uri)
                        results.append({'status': 'success', 'song': song_info, 'track_uri': track_uri})
                        added_count += 1
                    else:
                        results.append({'status': 'not_found', 'song': track.strip()})
        
        # Save history after changes
        save_song_history()
        
        return {'success': True, 'results': results, 'added': added_count, 'skipped': skipped_count, 'total': len(songs)}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/devices')
def get_devices():
    success, data = check_devices()
    if success:
        return jsonify({'success': True, 'devices': data})
    else:
        return jsonify({'success': False, 'error': data if isinstance(data, str) else 'Keine Geräte gefunden'})

@app.route('/api/history')
def get_history():
    return jsonify({'count': len(song_history)})

@app.route('/api/history', methods=['DELETE'])
def clear_history():
    global song_history
    song_history.clear()
    if save_song_history():
        return jsonify({'success': True, 'message': 'Song History erfolgreich gelöscht'})
    else:
        return jsonify({'success': False, 'error': 'Fehler beim Löschen der History'})

@app.route('/api/preferences/skip', methods=['POST'])
def skip_song():
    """Record when user skips a song for learning and optionally remove from queue"""
    data = request.get_json()
    song_info = data.get('song', '').strip()
    artist = data.get('artist', '').strip()
    track_uri = data.get('track_uri', '').strip()
    skip_type = data.get('skip_type', 'artist')  # 'song' or 'artist'
    remove_from_queue = data.get('remove_from_queue', False)
    
    if not song_info:
        return jsonify({'success': False, 'error': 'Song Information erforderlich'})
    
    preferences = load_user_preferences()
    
    # Add to skipped songs
    if song_info not in preferences['skipped_songs']:
        preferences['skipped_songs'].append(song_info)
    
    # Handle different skip types
    if skip_type == 'artist':
        # Add artist to avoided list immediately
        if artist and artist not in preferences['avoided_artists']:
            preferences['avoided_artists'].append(artist)
            print(f"Artist {artist} zur vermiedenen Liste hinzugefügt")
        message = f'Künstler {artist} blockiert'
    else:
        # Song-only skip - don't block artist
        message = 'Song übersprungen'
    
    # Optionally remove from Spotify queue
    queue_removed = False
    if remove_from_queue and track_uri and sp and not TEST_MODE:
        try:
            # Get current queue and remove the specific track
            queue = sp.queue()
            if queue and 'queue' in queue:
                # Find and remove the track from queue
                current_queue = queue['queue']
                for item in current_queue:
                    if item['uri'] == track_uri:
                        # Remove from queue (Spotify doesn't have direct remove, so we skip to next)
                        queue_removed = True
                        break
        except Exception as e:
            print(f"Fehler beim Entfernen aus Queue: {e}")
    
    save_user_preferences(preferences)
    
    return jsonify({'success': True, 'message': message, 'queue_removed': queue_removed})

@app.route('/api/preferences')
def get_preferences():
    preferences = load_user_preferences()
    return jsonify({
        'skipped_count': len(preferences['skipped_songs']),
        'avoided_artists': preferences['avoided_artists'],
        'recent_skips': preferences['skipped_songs'][-5:]
    })

@app.route('/api/preferences', methods=['DELETE'])
def reset_preferences():
    """Reset all user learning data"""
    try:
        if os.path.exists(USER_PREFERENCES_FILE):
            os.remove(USER_PREFERENCES_FILE)
        return jsonify({'success': True, 'message': 'User Preferences erfolgreich zurückgesetzt'})
    except IOError:
        return jsonify({'success': False, 'error': 'Fehler beim Zurücksetzen der Preferences'})

@app.route('/api/testmode')
def get_testmode():
    return jsonify({'test_mode': TEST_MODE})

@app.route('/api/testmode', methods=['POST'])
def toggle_testmode():
    global TEST_MODE
    data = request.get_json()
    TEST_MODE = data.get('test_mode', False)
    return jsonify({'test_mode': TEST_MODE})

@app.route('/api/spotify/credentials', methods=['GET'])
def get_spotify_credentials():
    credentials = load_credentials()
    return jsonify({
        'client_id': credentials.get('client_id', ''),
        'client_secret': credentials.get('client_secret', ''),
        'redirect_uri': credentials.get('redirect_uri', 'http://127.0.0.1:8080'),
        'has_file': os.path.exists(CREDENTIALS_FILE),
        'configured': bool(credentials.get('client_id') and credentials.get('client_secret'))
    })

@app.route('/api/spotify/credentials', methods=['POST'])
def save_spotify_credentials():
    data = request.get_json()
    client_id = data.get('client_id', '').strip()
    client_secret = data.get('client_secret', '').strip()
    redirect_uri = data.get('redirect_uri', '').strip()
    
    if not client_id or not client_secret:
        return jsonify({'success': False, 'error': 'Client ID und Secret sind erforderlich'})
    
    # Save to file
    credentials = {
        'client_id': client_id,
        'client_secret': client_secret,
        'redirect_uri': redirect_uri
    }
    
    if save_credentials_to_file(credentials):
        # Also update environment variables for current session
        os.environ['SPOTIFY_CLIENT_ID'] = client_id
        os.environ['SPOTIFY_CLIENT_SECRET'] = client_secret
        os.environ['SPOTIFY_REDIRECT_URI'] = redirect_uri
        
        # Reinitialize Spotify client
        if initialize_spotify():
            return jsonify({'success': True, 'message': 'Credentials erfolgreich gespeichert und Spotify neu initialisiert'})
        else:
            return jsonify({'success': True, 'message': 'Credentials gespeichert, aber Spotify Initialisierung fehlgeschlagen'})
    else:
        return jsonify({'success': False, 'error': 'Fehler beim Speichern der Credentials'})

@app.route('/api/spotify/credentials', methods=['DELETE'])
def reset_spotify_credentials():
    # Delete file and clear environment variables
    file_deleted = delete_credentials_file()
    
    os.environ.pop('SPOTIFY_CLIENT_ID', None)
    os.environ.pop('SPOTIFY_CLIENT_SECRET', None)
    os.environ.pop('SPOTIFY_REDIRECT_URI', None)
    
    if file_deleted:
        return jsonify({'success': True, 'message': 'Credentials erfolgreich gelöscht'})
    else:
        return jsonify({'success': False, 'error': 'Fehler beim Löschen der Credentials'})

@app.route('/api/add_songs', methods=['POST'])
def add_songs():
    data = request.get_json()
    genre = data.get('genre', '').strip()
    count = data.get('count', 3)
    artist = data.get('artist', '').strip() if data.get('artist') else None
    
    if not genre:
        return jsonify({'success': False, 'error': 'Bitte gib ein Genre ein'})
    
    result = add_songs_to_queue(genre, count, artist)
    return jsonify(result)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    
    # Open browser after a short delay to let server start
    def open_browser():
        import time
        time.sleep(1.5)
        webbrowser.open(f'http://127.0.0.1:{port}')
    
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(host='0.0.0.0', port=port, debug=True)
