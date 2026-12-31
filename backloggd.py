import requests
import re
from requests import Response
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

import globals

def get_cookies():
    return globals.cache.get('backloggd', {}).get('cookies', {})

def request_necessary_cookies():
    # Backloggd sometimes uses cookies to determine that you are not a bot, get those

    if 'backloggd' not in globals.cache:
        globals.cache['backloggd'] = {}

    id_of_any_in_loaded_page = 'primary-nav'

    print("Getting cookies", end='\r')

    options = webdriver.FirefoxOptions()
    options.add_argument("--headless")

    driver = webdriver.Firefox(options)
    driver.get('https://www.backloggd.com')
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, id_of_any_in_loaded_page)))
    cookie_list = driver.get_cookies()
    driver.close()

    globals.cache['backloggd']['cookies'] = {}

    for cookie in cookie_list:
        globals.cache['backloggd']['cookies'][cookie['name']] = cookie['value']

    print("Getting cookies - done")

def make_backloggd_request(url, params):
    is_second_attempt = False
    while True:
        cookies = get_cookies()

        r = requests.get(url=url, params=params, cookies=cookies)
        content = str(r.content)

        if content.find("a measure against bots") >= 0:
            if is_second_attempt:
                raise ConnectionError("Couldn't get needed cookies from backloggd")
            request_necessary_cookies()
            is_second_attempt = True
        else:
            return r

def scour_games(username, extra_search_params):
    games = []
    url = "https://backloggd.com/u/" + username + "/games/backlog/by/added/" +\
          "type:played,playing" + (",backlog,wishlist;" if globals.settings.all_status else ";") +\
          extra_search_params
    params = {
        'format': 'turbo_stream',
        'page': 1
    }
    continue_search = True
    while continue_search:
        content = str(make_backloggd_request(url = url, params = params).content)
        matches = re.findall(r'(?:data-rating="(\d+)">(?:\\n|\\t)*<a )?href="/games/([^"]+)/"', content)
        for match in matches:
            game = { 'slug': match[1] }
            if match[0] != '':
                game['user_rating'] = int(match[0])
            games.append(game)
        continue_search = len(matches) > 0
        params['page'] += 1
    return games

def is_valid_username(username):
    if username is None or username == "":
        return False
    url = "https://backloggd.com/u/" + username + "/"
    return make_backloggd_request(url=url, params={}).status_code == 200

def get_username():
    if 'backloggd' not in globals.cache:
        globals.cache['backloggd'] = {}
    username = globals.cache['backloggd'].get('username', '')

    request_count = 0
    while not is_valid_username(username):
        if request_count > 0:
            print("invalid username:", username)
        username = input("enter your Backloggd username: ")
        request_count += 1

    globals.cache['backloggd']['username'] = username
    return username

def get_game_list():
    globals.progress_message("Getting log data from Backloggd")

    username = get_username()

    if 'games' not in globals.cache:
        globals.cache['games'] = []
    games = globals.cache['games']

    # only get play years if we're going to use it, it makes getting the data slower
    if globals.settings.year_tag == globals.YearTag.PLAY_YEAR:
        for year in range(globals.settings.log_years[0], globals.settings.log_years[1] + 1):
            extra_param = 'played_year:' + str(year) + ';'
            found_games = scour_games(username, extra_param)
            for found_game in found_games:
                target_game = None
                for game in games:
                    if game['slug'] == found_game['slug']:
                        target_game = game
                        break

                if target_game is None:
                    target_game = { 'slug' : found_game['slug'] }
                    games.append(target_game)

                if 'played_year' not in target_game:
                    target_game['played_year'] = [ year ]
                else:
                    target_game['played_year'].append(year)

                if 'user_rating' in found_game:
                    target_game['user_rating'] = found_game['user_rating']
    else:
        extra_param = 'played_year:' + str(globals.settings.log_years[0]) + ',' + str(globals.settings.log_years[1])
        slugs = scour_games(username, extra_param)
        for slug in slugs:
            games.append({ 'slug' : slug })

    globals.save_cache()
