import json
import os
import re
from datetime import datetime
import colorama
from enum import Enum

import igdb

MIN_YEAR = 1980
MAX_YEAR = datetime.now().year + 5

class Steps:
    Backloggd = 0x1
    Igdb = 0x2
    DownloadCovers = 0x4
    Cards = 0x8

class YearTag(Enum):
    PLAY_YEAR = 1
    RELEASE_YEAR = 2
    NONE = 3

class BleedMode(Enum):
    BLEED = 1
    NONE = 2
    DEBUG = 3

class Settings:
    steps       = Steps.Backloggd | Steps.Igdb | Steps.DownloadCovers | Steps.Cards
    year_tag    = YearTag.PLAY_YEAR
    all_status  = True
    bleed_mode  = BleedMode.BLEED
    log_years   = [ MIN_YEAR, MAX_YEAR ]
    invert_colors = False

cache = {}
settings = Settings()

def load_cache():
    global cache
    try:
        with open("generated/cache.json", "r") as f:
            cache = json.load(f)
    except FileNotFoundError:
        cache = dict()

def save_cache():
    global cache
    filename = 'generated/cache.json'
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, "w") as f:
        json.dump(cache, f, indent=4)

def clear_games():
    global cache
    cache['games'] = []

def progress_message(message):
    print(message)

def warning_message(message):
    print(colorama.Fore.YELLOW + message + colorama.Style.RESET_ALL)

def boolify_arg(arg):
    try:
        return int(arg) != 0
    except ValueError:
        pass
    return arg.lower() in ['true', 't', 'y', 'yes' ]

def parse_arg(arg):
    global settings
    global cache

    split_arg = arg.split('=')
    if len(split_arg) == 0:
        return

    match split_arg[0].lower():
        case '-steps':
            settings.steps = 0
            if len(split_arg) > 1:
                for step in split_arg[1].split(','):
                    match step.lower():
                        case 'backloggd':
                            settings.steps |= Steps.Backloggd
                        case 'igdb':
                            settings.steps |= Steps.Igdb
                        case 'download_covers':
                            settings.steps |= Steps.DownloadCovers
                        case 'cards':
                            settings.steps |= Steps.Cards
                        case _:
                            print("invalid step:", step)

        case '-games':
            if settings.year_tag == YearTag.PLAY_YEAR:
                settings.year_tag = YearTag.RELEASE_YEAR
            settings.steps &= ~Steps.Backloggd
            clear_games()
            if len(split_arg) > 1:
                for game_slug in split_arg[1].split(','):
                    cache['games'].append( { "slug": game_slug })

        case '-backloggd_username':
            if len(split_arg) >= 1:
                cache['backloggd']['username'] = split_arg[1]
            else:
                cache['backloggd'].pop('username', '')

        case '-all_status':
            settings.all_status = len(split_arg) == 1 or boolify_arg(split_arg[1])

        case '-year_tag':
            match '' if len(split_arg) == 1 else split_arg[1].lower():
                case 'release_year':
                    settings.year_tag = YearTag.RELEASE_YEAR
                case 'none':
                    settings.year_tag = YearTag.NONE
                case _:
                    settings.year_tag = YearTag.PLAY_YEAR

        case '-log_years':
            if len(split_arg) == 1 or split_arg[1].lower() == 'none':
                settings.log_years = None
                if settings.year_tag == YearTag.PLAY_YEAR:
                    settings.year_tag = YearTag.RELEASE_YEAR
            elif split_arg[1].lower() == 'any':
                settings.log_years = [ MIN_YEAR, MAX_YEAR ]
            else:
                match = re.search(r'^\d+$', split_arg[1])
                if match is not None:
                    y = int(match.group())
                    settings.log_years = [ y, y ]
                else:
                    match = re.search(r'^(\d*)-(\d*)$', split_arg[1])
                    if match is None:
                        warning_message('invalid log_years argument: '+ arg)
                    else:
                        try:
                            y_min = int(match.group(1))
                        except ValueError:
                            warning_message('invalid min year in log_years argument: '+ arg)
                            y_min = MIN_YEAR
                        try:
                            y_max = int(match.group(2))
                        except ValueError:
                            warning_message('invalid max year in log_years argument: '+ arg)
                            y_max = MAX_YEAR
                        settings.log_years = [y_min, y_max]

        case '-bleed_mode':
            match '' if len(split_arg) == 1 else split_arg[1].lower():
                case 'none':
                    settings.bleed_mode = BleedMode.NONE
                case 'debug':
                    settings.bleed_mode = BleedMode.DEBUG
                case _:
                    settings.bleed_mode = BleedMode.BLEED

        case '-invert_colors':
            settings.invert_colors = len(split_arg) == 1 or boolify_arg(split_arg[1])

        case _:
            warning_message('unknown argument: ' + arg)

def parse_args(args):
    for arg in args:
        parse_arg(arg)
