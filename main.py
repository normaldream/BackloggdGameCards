import sys

import globals
import backloggd
import igdb
import card_gen

def main():
    globals.load_cache()

    globals.parse_args(sys.argv[1:])

    if globals.settings.steps & globals.Steps.Backloggd:
        globals.clear_games()
        backloggd.get_game_list()

    if globals.settings.steps & globals.Steps.Igdb:
        igdb.get_igdb_info()

    if globals.settings.steps & globals.Steps.DownloadCovers:
        igdb.download_covers()

    if globals.settings.steps & globals.Steps.Cards:
        card_gen.generate_cards()

main()
