# Spotify_Playlist

Builds a private Spotify playlist from your liked songs, filtered by the genres you type in.

## Setup
1. Create an app at https://developer.spotify.com/dashboard and add the redirect URI `http://127.0.0.1:8888/callback`.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in your client ID and secret.

## Run
`python Automated_Playlist.py`, then enter your genres and a playlist title.