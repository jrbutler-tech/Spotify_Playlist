import sqlite3
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import random
import os
from dotenv import load_dotenv

# Load app info (client id, secret, redirect URI) from the .env file
load_dotenv()
for name in ("SPOTIPY_CLIENT_ID", "SPOTIPY_CLIENT_SECRET", "SPOTIPY_REDIRECT_URI"):
    if not os.getenv(name):
        raise SystemExit(f"Missing {name}. Copy .env.example to .env and fill it in.")

# Permissions Needed to modify my account
SCOPE = "playlist-modify-public playlist-modify-private user-library-read user-read-private"

# spotipy reads the SPOTIPY_* variables from the environment automatically
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope=SCOPE))


def initialize_db(db_file="artists.db"):
    # Connects to DB (creates file)
    con = sqlite3.connect(db_file)
    # Create a cursor object
    cur = con.cursor()
    # Create table if it doesn't exist
    cur.execute("""
    CREATE TABLE IF NOT EXISTS artists (
                artist_id TEXT PRIMARY KEY,
                artist TEXT,
                genre TEXT
                )
                """)
    con.commit()
    return con, cur


def initialize_bad_tracks_db(db_file="spotify_errors.db"):
    # Connects to DB (creates file)
    con = sqlite3.connect(db_file)
    cur = con.cursor()
    # Create table if it doesn't exist
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bad_tracks (
                track_id TEXT PRIMARY KEY,
                reason TEXT
                )
                """)
    con.commit()
    return con, cur


conn, cursor = initialize_bad_tracks_db()


def is_bad_track(track_id):
    cursor.execute("SELECT 1 FROM bad_tracks WHERE track_id = ?", (track_id,))
    return cursor.fetchone() is not None


def add_bad_track(track_id, reason):
    cursor.execute(
        "INSERT OR IGNORE INTO bad_tracks (track_id, reason) VALUES (?, ?)",
        (track_id, reason)
    )
    conn.commit()


user = sp.current_user()
print(f"Logged in as {user['display_name']}")

# Collects songs from liked songs


def get_saved_tracks(sp, total_limit=None):
    all_items = []
    offset = 0
    while True:
        batch = sp.current_user_saved_tracks(
            limit=50,
            offset=offset
        )
        items = batch['items']
        if not items:
            break
        all_items.extend(items)
        offset += len(items)
        if total_limit and len(all_items) >= total_limit:
            break
    if total_limit:
        all_items = all_items[:total_limit]
    return all_items


results = get_saved_tracks(sp, total_limit=610)


# Collects filtered songs

def genre_playlist(sp, results, genre_filter: list, limit):
    con, cur = initialize_db()
    filtered_playlist = []
    genre_filter_lower = [g.lower() for g in genre_filter]
    random.shuffle(results)

    def filter_tracks_by_genre(tracks, genre_filter_lower, limit):
        filtered_tracks = []
        for item in tracks:
            track = item['track']
            # Special Case: No Artists
            if len(track['artists']) == 0:
                continue
            artist_id = track['artists'][0]['id']
            artist_name = track['artists'][0]['name']
            # Fetch genres from DB or Spotify API
            cur.execute(
                "SELECT genre FROM artists WHERE artist_id = ?", (artist_id,)
            )
            row = cur.fetchone()
            # Artist found in database
            if row:
                artist_genres = row[0].split(",")
            else:
                try:
                    genres = sp.artist(artist_id)['genres']
                except:
                    genres = []
                # Store in DB for future use
                cur.execute(
                    "INSERT OR IGNORE INTO artists (artist_id, artist, genre) Values (?, ?, ?)",
                    (artist_id, artist_name, ",".join(genres))
                )
                con.commit()
                artist_genres = genres
            artist_genres_lower = [g.lower() for g in artist_genres]
            if any(g in genre_filter_lower for g in artist_genres_lower):
                filtered_tracks.append(track['uri'])
                if len(filtered_tracks) >= limit:
                    break
        return filtered_tracks
    filtered_playlist = filter_tracks_by_genre(
        results, genre_filter_lower, limit)
    return filtered_playlist


def uri_to_id(uri):
    return uri.split(":")[-1]


def valid_seed_tracks(sp, uris, market='US', max_seeds=5):
    seeds = []
    for uri in uris:
        try:
            uri_id = uri_to_id(uri)
            track_id = sp.track(uri_id)
            if track_id.get("is_local"):
                continue
            if not track_id.get("is_playable", False):
                continue

            if track_id.get("type") != "track":
                continue
            if market not in track_id.get("available_markets", []):
                continue
            seeds.append(uri_id)
            if len(seeds) == max_seeds:
                break
        except spotipy.SpotifyException:
            continue
    return seeds


def verify(track):
    if track.get('is_playable') and "US" in track.get("available_markets", []):
        if track.get('type') == 'track':
            return True
    return False


def get_recommended_songs(filtered_playlist, limit):
    query = " ".join(filtered_genres)
    search = sp.search(q=query, type='track', limit=50)
    items = search['tracks']['items']
    if not items:
        return filtered_playlist[:limit]
    candidates = [t for t in items if verify(t)]
    existing_ids = {uri_to_id(uri) for uri in filtered_playlist}
    new_tracks = []
    for track in candidates:
        track_id = track['id']
        if track_id in existing_ids:
            continue
        new_tracks.append(track['uri'])
        if len(new_tracks) >= limit:
            break
    print("New tracks added:", len(new_tracks))
    filtered_playlist.extend(new_tracks)
    return filtered_playlist[:limit]


def parse_text(texts: str):
    clean_text = texts.split(",")
    valid_text = []
    for t in clean_text:
        has_letter = any(char.isalpha() for char in t)
        if has_letter:
            valid_text.append(t.strip().lower())
    if len(valid_text) == 0:
        return None
    return valid_text


    # Generate filtered list
genres = parse_text(input("Input Desired genres: "))
filtered_genres = genres
filtered_tracks = genre_playlist(
    sp, results, filtered_genres, 20)

refined_playlist = get_recommended_songs(filtered_tracks, 20)
# Create a New Playlist

playlist_title = input("Input Playlist Title: ")
playlist = sp.user_playlist_create(
    user=user['id'],
    name=playlist_title,
    public=False,
    description=""
)


sp.playlist_add_items(
    playlist_id=playlist['id'],
    items=refined_playlist
)
print(f"Playlist: {playlist['name']} was successfully created.")
