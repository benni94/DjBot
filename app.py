from flask import Flask, render_template, request, jsonify
import ollama
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import threading
import time

app = Flask(__name__)

# Ollama Model Configuration
OLLAMA_MODEL = "phi3:mini"  # Ändere dies zu "llama3.1:8b" oder einem anderen Modell

# Song History to prevent duplicates
song_history = set()

# Test Mode - set to True to disable Spotify API calls
TEST_MODE = False

# Spotify Setup
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(client_id="57932969e9f5414589c55666ace4d39d",
                                               client_secret="34139230823849068064e8641ece3822",
                                               redirect_uri="http://127.0.0.1:8080",
                                               scope="user-modify-playback-state user-read-playback-state"))

def check_devices():
    try:
        devices = sp.devices()
        if not devices['devices']:
            return False, []
        return True, [d['name'] for d in devices['devices']]
    except Exception as e:
        return False, str(e)

def add_songs_to_queue(genre, count=3, artist=None):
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
