import ollama
import spotipy
from spotipy.oauth2 import SpotifyOAuth

# Ollama Model Configuration
OLLAMA_MODEL = "phi4"  # Ändere dies zu "llama3.1:8b" oder einem anderen Modell phi3:mini

# Song History to prevent duplicates
song_history = set()

# Test Mode - set to True to disable Spotify API calls
TEST_MODE = False

# 1. Spotify Setup (Credentials von Spotify Developer Dashboard)
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(client_id="57932969e9f5414589c55666ace4d39d",
                                               client_secret="34139230823849068064e8641ece3822",
                                               redirect_uri="http://127.0.0.1:8080",
                                               scope="user-modify-playback-state user-read-playback-state"))

def check_devices():
    devices = sp.devices()
    if not devices['devices']:
        print("Kein aktives Gerät gefunden. Bitte starte Spotify auf einem Gerät.")
        return False
    print(f"Verfügbare Geräte: {[d['name'] for d in devices['devices']]}")
    return True

def add_songs_to_queue(genre, count=3, artist=None):
    # 2. Ollama nach Musik fragen
    if artist:
        prompt = f"Gib mir genau {count} {genre}-Songs ähnlich wie {artist}. Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
    else:
        prompt = f"Gib mir genau {count} {genre}-Songs. Format: 'Künstler - Song Titel' (eine pro Zeile). Keine Erklärungen, nur die Liste."
    response = ollama.chat(model=OLLAMA_MODEL, messages=[{'role': 'user', 'content': prompt}])
    songs = response['message']['content'].strip().split('\n')
    
    # 3. Songs bei Spotify suchen und abspielen
    added_count = 0
    skipped_count = 0
    
    print(f"\n{'TEST MODE - ' if TEST_MODE else ''}Verarbeite {len(songs)} Songs...")
    
    for track in songs:
        if track.strip():
            if TEST_MODE:
                # Test Mode: Simulate without Spotify API calls
                print(f"TEST: Würde suchen: {track.strip()}")
                # Simulate finding a song
                fake_track_info = f"TEST: {track.strip()} (simuliert)"
                fake_uri = f"test:uri:{hash(track.strip())}"
                
                if fake_uri in song_history:
                    print(f"TEST: Übersprungen (bereits hinzugefügt): {fake_track_info}")
                    skipped_count += 1
                    continue
                
                print(f"TEST: Hinzugefügt (simuliert): {fake_track_info}")
                song_history.add(fake_uri)
                added_count += 1
            else:
                # Normal Mode: Real Spotify API calls
                results = sp.search(q=track, limit=1, type='track')
                items = results['tracks']['items']
                if items:
                    track_uri = items[0]['uri']
                    track_info = f"{items[0]['name']} - {items[0]['artists'][0]['name']}"
                    
                    # Prüfen ob Song bereits in History
                    if track_uri in song_history:
                        print(f"Übersprungen (bereits hinzugefügt): {track_info}")
                        skipped_count += 1
                        continue
                    
                    sp.add_to_queue(track_uri)
                    song_history.add(track_uri)
                    print(f"Hinzugefügt: {track_info}")
                    added_count += 1
                else:
                    print(f"Nicht gefunden: {track.strip()}")
    
    mode_text = "TEST MODE - " if TEST_MODE else ""
    print(f"\n{mode_text}{added_count} von {len(songs)} Songs hinzugefügt")
    if skipped_count > 0:
        print(f"{mode_text}{skipped_count} Songs übersprungen (bereits in History)")

def main():
    print("=== Spotify Music Bot ===")
    print("Gib 'exit' ein zum Beenden")
    print(f"Song History: {len(song_history)} Songs gespeichert")
    if TEST_MODE:
        print("⚠️  TEST MODE AKTIV - Keine Spotify API Calls!")
    
    if not TEST_MODE and not check_devices():
        return
    
    while True:
        try:
            genre = input("\nWelches Genre möchtest du hören? ").strip()
            
            if genre.lower() == 'exit':
                print("Auf Wiedersehen!")
                break
            
            if not genre:
                print("Bitte gib ein Genre ein.")
                continue
            
            try:
                count = int(input(f"Wie viele {genre}-Tracks? (Standard: 3) ") or "3")
            except ValueError:
                count = 3
            
            artist = input("Optionaler Künstler für ähnliche Songs (Enter für keine): ").strip()
            
            if artist:
                print(f"\nSuche {count} {genre}-Tracks ähnlich wie {artist}...")
            else:
                print(f"\nSuche {count} {genre}-Tracks...")
            
            add_songs_to_queue(genre, count, artist if artist else None)
            
        except KeyboardInterrupt:
            print("\nAuf Wiedersehen!")
            break
        except Exception as e:
            print(f"Fehler: {e}")

if __name__ == "__main__":
    main()