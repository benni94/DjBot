from flask import Flask, render_template, request, jsonify
import ollama
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import threading
import time
import os
import json

app = Flask(__name__)

# Ollama Model Configuration
OLLAMA_MODEL = "phi3:mini"  # Ändere dies zu "llama3.1:8b" oder einem anderen Modell

# Song History to prevent duplicates
song_history = set()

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
        if artist:
            prompt = f"Gib mir genau {count} {genre}-Songs ähnlich wie {artist}. Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
        else:
            prompt = f"Gib mir genau {count} {genre}-Songs. Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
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
                        results.append({'status': 'skipped', 'song': fake_song_info})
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
                        
                        # Prüfen ob Song bereits in History
                        if track_uri in song_history:
                            results.append({'status': 'skipped', 'song': song_info})
                            skipped_count += 1
                            continue
                        
                        sp.add_to_queue(track_uri)
                        song_history.add(track_uri)
                        results.append({'status': 'success', 'song': song_info})
                        added_count += 1
                    else:
                        results.append({'status': 'not_found', 'song': track.strip()})
        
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
    app.run(host='0.0.0.0', port=5000, debug=True)
