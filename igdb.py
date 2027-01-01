import datetime
import time
from itertools import batched
from tqdm import tqdm
import sys
from pwinput import pwinput
import requests
import globals
import os

def acquire_auth():
    acquired_auth = False

    while not acquired_auth:
        auth = globals.cache['igdb_auth']

        url = "https://id.twitch.tv/oauth2/token"

        if not 'client_id' in auth:
            auth['client_id'] = input("enter client id (https://dev.twitch.tv/console/apps > Manage):")

        if sys.stdin and sys.stdin.isatty():
            client_secret = pwinput('enter client secret (https://dev.twitch.tv/console/apps > Manage):')
        else:
            globals.warning_message('warning: you are running the script outside of a terminal environment, '
                'the secret will be shown in plain text')
            client_secret = input('enter client secret (https://dev.twitch.tv/console/apps > Manage):')

        params = {
            'client_id': auth['client_id'],
            'client_secret': client_secret,
            'grant_type': 'client_credentials'
        }
        auth["date"] = time.time()

        r = requests.post(url = url, params = params)

        if r.status_code == 200:
            auth_data = r.json()
            auth['access_token'] = auth_data['access_token']
            auth['expires_in'] = auth_data['expires_in']
            auth['token_type'] = auth_data['token_type']
            acquired_auth = True
        else:
            print(r)
            print(r.text)
            print("invalid igdb credentials request")

def validate_auth():
    if 'igdb_auth' not in globals.cache:
        globals.cache['igdb_auth'] = {}
    auth = globals.cache['igdb_auth']
    if not "client_id" in auth or not 'access_token' in auth:
        print("missing credentials")
        acquire_auth()
    elif 'date' in auth and 'expires_in' in auth and auth['date'] + auth['expires_in'] <= time.time():
        print("credentials out of date")
        acquire_auth()

def make_igdb_request(url, body):
    validate_auth()

    has_response = False
    while not has_response:
        auth = globals.cache['igdb_auth']
        headers = {
            "Client-ID": auth['client_id'],
            "Authorization": "Bearer " + auth['access_token'],
        }
        r = requests.post(url=url, data=body, headers=headers)

        if r.status_code == 200:
            has_response = True
        elif r.status_code == 401:
            print("invalid igdb credentials")
            acquire_auth()
        else:
            print("multiple unknown errors querying igdb:")
            print("url:", url)
            print("body:", body)
            print(r.content)
            input("try again?")
    return r

def get_main_games_data():
    if 'games' not in globals.cache:
        return
    games = globals.cache['games']
    if len(games) == 0:
        return

    url = "https://api.igdb.com/v4/games"
    slugs = []
    for game in games:
        slugs.append('"' + game['slug'] + '"')

    #the max limit is 500
    for slug_batch in batched(slugs, 500):
        body = "fields id, name, slug," \
               "alternative_names.name, involved_companies.company.name, involved_companies.developer, platforms.name,"\
               "first_release_date, game_type.type, franchise.name, game_engines.name, game_localizations," \
               "storyline, summary, genres.name, keywords.name, parent_game.name, themes.name;" \
               "limit " + str(len(slug_batch)) +";" \
               "where slug = (" + ','.join(slug_batch) + ");"

        games_info = make_igdb_request(url=url, body=body).json()
        for game_info in games_info:
            for game in games:
                if game['slug'] == game_info['slug']:
                    for data_key in game_info.keys():
                        if data_key != 'slug':
                            game[data_key] = game_info[data_key]
                    continue

def make_release_dates_readable():
    for game in globals.cache['games']:
        if 'first_release_date' in game:
            date = datetime.datetime.fromtimestamp(game['first_release_date'])
            game['first_release_date'] = date.strftime('%Y-%m-%d')

def cleanup_ids(game_key, inner_name):
    for game in globals.cache['games']:
        if game_key in game:
            if isinstance(game[game_key], list):
                new_list = []
                for val_dict in game[game_key]:
                    new_list.append(val_dict[inner_name])
                game[game_key] = new_list
            else:
                game[game_key] = game[game_key][inner_name]

def cleanup_developers():
    for game in globals.cache['games']:
        developers = []
        if 'involved_companies' in game:
            for involved_company in game.pop('involved_companies'):
                if involved_company['developer']:
                    developers.append(involved_company['company']['name'])
        if len(developers) > 0:
            game['developers'] = developers

def get_covers_id():
    games = globals.cache['games']

    localisation_ids = []
    game_ids = []
    for game in games:
        game_ids.append(str(game['id']))
        if 'game_localizations' in game:
            for localization_id in game['game_localizations']:
                localisation_ids.append(str(localization_id))

    url = 'https://api.igdb.com/v4/covers'
    body_base = 'fields game, game_localization, image_id;`\
                `where game=(' + ','.join(game_ids) + ')' + \
                (' | game_localization=(' + ','.join(localisation_ids) + ')' if len(localisation_ids) > 0 else '') + ';'
    count = make_igdb_request(url=url + '/count', body=body_base).json()['count']
    data_artworks = []
    for offset in range(0, count, 500):
        r = make_igdb_request(url=url, body=body_base + 'sort id; limit 500; offset ' + str(offset) + ';').json()
        data_artworks += r

    for game in games:
        game_covers = []
        game['covers'] = game_covers

        for artwork in data_artworks:
            if artwork.get('game_localization') in game.get('game_localizations', []):
                game_covers.append(artwork['image_id'])
            elif artwork.get('game') == game['id']:
                game_covers.append(artwork['image_id'])

        if 'game_localizations' in game:
            game.pop('game_localizations')

def check_igdb_image_types():
    print(make_igdb_request(url="https://api.igdb.com/v4/image_types", body='fields name; limit 100;').json())

def download_covers():
    globals.progress_message("Downloading covers")

    cover_info = []
    for game in globals.cache['games']:
        if 'covers' in game:
            for cover in game['covers']:
                cover_info.append({ 'game_slug' : game['slug'], 'id' : cover })

    for cover in tqdm(cover_info, file=sys.stdout):
        tries = 0
        while tries < 3:
            url = 'https://images.igdb.com/igdb/image/upload/t_720p_2x/' + cover['id'] + '.png'
            r = requests.get(url)
            tries += 1
            if r.status_code == 200:
                filename = 'generated/covers/' + str(cover['game_slug']) + '/' + cover['id'] + '.png'
                os.makedirs(os.path.dirname(filename), exist_ok=True)
                with open(filename, "wb") as f:
                    f.write(r.content)
                break
            else:
                print("failed to download cover from igdb:", cover['id'])

def get_igdb_info():
    globals.progress_message("Getting game data from IGDB")

    get_main_games_data()

    make_release_dates_readable()
    cleanup_developers()
    cleanup_ids('platforms', 'name')
    cleanup_ids('alternative_names', 'name')
    cleanup_ids('game_type', 'type')
    cleanup_ids('franchise', 'name')
    cleanup_ids('game_engines', 'name')
    cleanup_ids('genres', 'name')
    cleanup_ids('keywords', 'name')
    cleanup_ids('parent_game', 'name')
    cleanup_ids('themes', 'name')

    get_covers_id()

    globals.save_cache()
