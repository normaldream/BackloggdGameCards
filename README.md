# Introduction

Uses Backloggd and IGDB data to create (MPC compatible) printable cards as a way to give some physicality to your digital playing history.

The generated cards are fit for printing on standard poker card size. The images are generated at a 480 dpi in order to avoid resizing cover images as much as possible, and with a bleed of 57 pixels to be printed by https://makeplayingcards.com.

The intent is to print one card per game for each year that you have played each game, with filenames made to help you keep up with card front/backs when uploading to MPC.

The script will generate multiple possible card front for each game (one for each cover image), the filename will specify if the cover had to be cropped. I leave it to you to choose which one you'd rather use. You can instead show release year on card front by changing the `year_tag` parameter.

# Requirements

This is a python project, you will need to install python and install the following packages: `requests`, `selenium`, `tqdm`, `pwinput`, `pillow`.
FireFox is also needed for the Backloggd step.

You will need a twitch developer account to connect to the IGDB API. The script uses IGDB to get info and covers for each game.

The Backloggd step will temporarily open a firefox window in the background to copy cookies from your browser. Those cookies are generated when browsing the website to ensure you are not a bot. 
While this script does scour data, all it looks for is the played game data from the specified account, and doesn't send any of those data back anywhere.

# Arguments

- `-steps`: (default:`=backloggd,igdb,download_covers,cards`)
- `-games`: a list of igdb slugs (e.g. `=hollow-knight,lingo--1`). Slugs can be found in the url of any game page on igdb.com. If set, will skip the backloggd step to use this list instead. Disables `year_tagged`.
- `-backloggd_username`: Backloggd username. If not set, it will be asked instead the first time you run the script
- `-all_status`: (default: `=true`) look into games that you have in your Backlog/Wishlist even if they aren't marked as Played or Playing
- `-year_tag`: (default: `=play_year`) can be `play_year` to show the play year on each card front (will behave as `release_year` if not using backloggd data), `release_year` to show the game's release year or `none` to keep it empty
- `-log_years`: (default: `=any`)
  - `none` means ignore logs. Disables `year_tagged` (use this if you set games as played, but don't use logs)
  - `any` looks for games with any logs
  - `20XX-20YY` looks for games played between 20XX and 20YY (inclusive)
  - `20XX-` looks for games with logs after 20XX (inclusive)
  - `-20XX` looks for games with logs before 20XX (inclusive)
  - `20XX` looks for games with logs in 20XX exclusively
- `-bleed_mode`: (default: `=bleed`) can be `bleed` to add a bleed on each edge for printing, `none` to have no bleed, or `debug` to add a visible colored bleed for debug
- `-invert_colors`: (default: `=false`) if true, invert black and white on cards
