import os
from datetime import datetime
from itertools import combinations
from math import floor
from PIL import Image, ImageDraw, ImageFont, ImageOps
from PIL import PngImagePlugin
from tqdm import tqdm
import sys
import re

import globals

# Notes:
# card image size: 1314x1794 px
# including 57 px bleed on each side

LARGE_ENOUGH_NUMBER = 100
PngImagePlugin.MAX_TEXT_CHUNK = LARGE_ENOUGH_NUMBER * (1024**2)

card_size = (1314, 1794)

card_num = -1

class TextDef :
    position: tuple[int, int]
    text: str
    font_size: int
    absolute_pos: bool

    def __init__(self,  position, text, font_size, absolute_pos = False):
        self.position = position
        self.text = text
        self.font_size = font_size
        self.absolute_pos = absolute_pos

class CardResources:
    base: Image.Image
    debug_bleed: Image.Image

    decoration_left: Image.Image
    decoration_right: Image.Image
    icon_link: Image.Image
    icon_date: Image.Image
    icon_genre: Image.Image
    separator_top: Image.Image
    separator_bottom: Image.Image

    rating: list[Image.Image]

    _fonts = {}
    _fonts_italic = {}

    def get_font(self, size: float, italic = False) -> ImageFont.FreeTypeFont:
        str_size = str(size)
        font_dic = self._fonts_italic if italic else self._fonts
        if str_size not in font_dic:
            font_file = "resources/cmu.serif-italic.ttf" if italic else "resources/cmu.serif-roman.ttf"
            font_dic[str_size] = ImageFont.truetype(font_file, size)
        return font_dic[str_size]

resources = CardResources()

def make_rating_images(rsc: CardResources):
    spacing = 20

    rsc.rating = [Image.Image()] * 10
    with Image.open("resources/star-half.png") as img:
        rsc.rating[0] = img.copy()
    with Image.open("resources/star-full.png") as img:
        rsc.rating[1] = img.copy()

    for i in range(3, 10, 2):
        rsc.rating[i] = ImageOps.expand(rsc.rating[i - 2].copy(), (0, 0, spacing + rsc.rating[1].width, 0))
        rsc.rating[i].paste(rsc.rating[1], (rsc.rating[i].width - rsc.rating[1].width, 0))
    for i in range(2, 10, 2):
        rsc.rating[i] = ImageOps.expand(rsc.rating[i - 1].copy(), (0, 0, spacing + rsc.rating[0].width, 0))
        rsc.rating[i].paste(rsc.rating[0], (rsc.rating[i].width - rsc.rating[0].width, 0))

def load_resources():
    global resources
    resources = CardResources()
    resources.base = Image.new('RGB', (1314,1794), 0x00)
    with Image.open("resources/tag-decoration-left.png") as img:
        resources.decoration_left = img.copy()
    with Image.open("resources/tag-decoration-right.png") as img:
        resources.decoration_right = img.copy()
    with Image.open("resources/icon-link.png") as img:
        resources.icon_link = img.copy()
    with Image.open("resources/icon-release-date.png") as img:
        resources.icon_date = img.copy()
    with Image.open("resources/icon-genre.png") as img:
        resources.icon_genre = img.copy()
    with Image.open("resources/separator.png") as img:
        resources.separator_top = img.copy()
        resources.separator_bottom = resources.separator_top.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    with Image.open("resources/debug_bleed.png") as img:
        resources.debug_bleed = img.copy()
    make_rating_images(resources)

def unload_resources():
    global resources
    resources = CardResources()

def save_card(card: Image.Image, filename):
    if globals.settings.bleed_mode == globals.BleedMode.NONE:
        card = card.crop((57, 57, 1257, 1737))
    elif globals.settings.bleed_mode == globals.BleedMode.DEBUG:
        card.paste(resources.debug_bleed, (0, 0), resources.debug_bleed)
    card.save(filename)

def ver_num_to_label(num: int) -> str:
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    label = ''
    while True:
        last_label = num % 26
        num -= last_label
        label = alphabet[last_label] + label
        if num == 0:
            return "ver" + label

def generate_game_cards_fronts(game: dict) -> int:
    global card_num

    cover_imgs = []
    covers_ids = game.get('covers', [])

    for covers_id in covers_ids:
        try:
            with Image.open("generated/covers/" + game['slug'] + "/" + covers_id + ".png") as cover_img:
                cover_imgs.append(cover_img.convert('RGBA'))
        except FileNotFoundError:
            globals.warning_message("couldn't find cover " + covers_id + " for game " + game['name'])

    if len(cover_imgs) == 0:
        cover_img = Image.new('RGB', (1080, 1440), 0x00)
        draw_text_wrapped(cover_img, (0, 0, 1080, 1440), game['name'], 0xffffff,
                          resources.get_font(128), True, True)
        if globals.settings.invert_colors:
            cover_img = ImageOps.invert(cover_img)
        cover_imgs.append(cover_img)

    tags = []
    if globals.settings.year_tag == globals.YearTag.NONE:
        tags.append(None)
    elif globals.settings.year_tag == globals.YearTag.PLAY_YEAR and len(game.get('played_year', [])) > 0:
        for year in game['played_year']:
            tags.append(str(year))
    elif globals.settings.year_tag != globals.YearTag.NONE:
        if 'first_release_date' in game:
            release_date = datetime.strptime(game['first_release_date'], '%Y-%m-%d')
            tags.append(str(release_date.year))
        else:
            globals.warning_message("No release date for game " + game['name'])

    if len(tags) == 0:
        tags.append('Game')

    tag_font = resources.get_font(128)
    align = 28

    card_count = 0

    for tag in tags:
        tagged_card = resources.base.copy()

        if tag is not None:
            pos = (657, 1604)
            d = ImageDraw.Draw(tagged_card)
            bbox = d.textbbox(pos, tag, tag_font,'mt')
            d.text(pos, tag, 0xffffffff, tag_font, 'mt')

            pos = \
                int(bbox[0] - resources.decoration_left.width - align), \
                int(pos[1] + (bbox[3] - bbox[1] - resources.decoration_left.height) / 2)
            tagged_card.paste(resources.decoration_left, pos, resources.decoration_left)

            pos = int(pos[0] + resources.decoration_left.width + bbox[2] - bbox[0] + align * 2), pos[1]
            tagged_card.paste(resources.decoration_right, pos, resources.decoration_right)

        if globals.settings.invert_colors:
            tagged_card = ImageOps.invert(tagged_card)

        ver_num = 0
        for cover_img in cover_imgs:
            cropped = abs(cover_img.width / cover_img.height - 1080 / 1440) > 0.01
            cover_img_final = ImageOps.fit(cover_img, (1080, 1440))

            card_with_cover = tagged_card.copy()
            card_with_cover.paste(cover_img_final, (117, 117))

            filename = "generated/cards/card_" + str(card_num + card_count) + "_afront_" + ver_num_to_label(ver_num)
            if cropped:
                filename += "_CROPPED"
            filename += "_" + game['slug']

            save_card(card_with_cover, filename + ".png")
            ver_num += 1

        card_count += 1

    return card_count

def filter_keywords(keywords: list[str]):
    return []
    # TODO it'd be nice to filter keywords to display the interesting ones, like 'metroidvania' or 'rhythm',
    #  but there are too many to make a convenient list
    #return keywords

def wrap_text_centered(
        d: ImageDraw.ImageDraw,
        width: float,
        text: str,
        font: ImageFont.FreeTypeFont):
    words = text.replace('\n', ' ').split(' ')

    if len(words) <= 1:
        return text

    # calculate how many lines we will need
    line_count = 1
    test_line = words[0]
    for word in words[1:]:
        if font.getlength(test_line + " " + word) <= width:
            test_line = test_line + " " + word
        else:
            line_count += 1
            test_line = word

    if line_count == 1:
        return text

    # test every possible combination of line to see the one were the line length varies the least
    best_ratio = 100000000
    best_ratio_text = text

    for possible_cuts in combinations(range(1, len(words)), line_count - 1):
        lines = []

        prev_cut = 0
        for cut in possible_cuts:
            lines.append(' '.join(words[prev_cut : cut]))
            prev_cut = cut
        lines.append(' '.join(words[prev_cut:]))

        min_line_length = 10000000
        max_line_length = 0
        for line in lines:
            line_length = font.getlength(line)
            min_line_length = min(min_line_length, line_length)
            max_line_length = max(max_line_length, line_length)

        if max_line_length > width:
            continue

        ratio = max_line_length / min_line_length
        if ratio < best_ratio:
            best_ratio = ratio
            best_ratio_text = '\n'.join(lines)

    return best_ratio_text

def wrap_text_paragraph(
        d: ImageDraw.ImageDraw,
        box: tuple[float, float, float, float],
        text: str,
        font: ImageFont.FreeTypeFont,
        spacing: int):
    words = text.split(' ')

    res_text = ""
    cut_off = False

    for word in words:
        test = word if len(res_text) == 0 else res_text + " " + word
        bbox = d.multiline_textbbox((box[0], box[1]), test, font, spacing=spacing)

        if bbox[1] > box[3]:
            #couldn't fit any text
            cut_off = True
            return box, "", cut_off

        if bbox[2] <= box[2]:
            res_text = test
        else:
            #line too long, start new line
            test = res_text + "\n" + word
            bbox = d.multiline_textbbox((box[0], box[1]), test, font, spacing=spacing)
            if bbox[3] <= box[3]:
                res_text = test
            else:
                #paragraph too long, cut it off
                cut_off = True

                #insert ellipses
                while True:
                    test = res_text + " [...]"
                    test_bbox = d.multiline_textbbox((box[0], box[1]), test, font, spacing=spacing)
                    if test_bbox[2] <= box[2]:
                        res_text = test
                        break
                    else:
                        res_text = res_text.rsplit(' ', 1)[0]

                #add newline to enable a final justify
                res_text += "\n"
                break

    bbox = d.multiline_textbbox((box[0], box[1]), res_text, font, spacing=spacing)
    #d.rectangle(bbox, outline=0xffffffff)
    return (box[0], bbox[3] + spacing, box[2], box[3]), res_text, cut_off

def draw_text_wrapped(
        image: Image.Image,
        box: tuple[float, float, float, float],
        text: str,
        fill: int,
        font: ImageFont.FreeTypeFont,
        centered_horizontal: bool = False,
        centered_vertical: bool = False) -> float:

    d = ImageDraw.Draw(image)
    spacing = 4

    empty_line_height = d.textbbox((0, 0), "A", font)
    empty_line_height = empty_line_height[3] - empty_line_height[1]

    if centered_horizontal:
        # no need for per paragraph wrapping if we're not going to justify it
        texts = [ wrap_text_centered(d, box[2] - box[0], text, font) ]
    else:
        texts = text.split('\n')

        sub_box = box
        for i in range(len(texts)):
            if re.fullmatch(r'\s*', texts[i]):
                #empty line
                sub_box = sub_box[0], sub_box[1] + empty_line_height + spacing, sub_box[2], sub_box[3]
            else:
                sub_box, texts[i], cut_off = wrap_text_paragraph(d, sub_box, texts[i], font, spacing)
                if cut_off:
                    texts = texts[:i + 1]
                    while len(texts) > 0 and re.fullmatch(r'\s*', texts[len(texts) - 1]):
                        texts = texts[:len(texts) - 1]
                    break

    sub_box = box
    align = 'center' if centered_horizontal else 'justify'

    # we can't specify a width with justify, so we fill a full line with spaces at the start to
    # force taking up the whole width
    fill_text = "" if centered_horizontal else " " * floor((box[2] - box[0]) / font.getlength(" ")) + "\n"
    fill_text_height = 0 if centered_horizontal else empty_line_height + spacing + 14
    #fill_text_height = d.textbbox((0, 0), fill_text, font)[3] + spacing / 2

    for text in texts:
        if len(text) == 0:
            text = " "
        text_bbox = d.multiline_textbbox((sub_box[0], sub_box[1]), text, font, spacing=spacing)
        pos = \
            (sub_box[0] + sub_box[2] - text_bbox[2] + text_bbox[0]) / 2 if centered_horizontal else sub_box[0], \
            ((sub_box[1] + sub_box[3] - text_bbox[3] + text_bbox[1]) / 2 if centered_vertical else sub_box[1]) - fill_text_height
        d.multiline_text(pos, fill_text + text, fill, font, spacing=spacing, align=align)#, width = box[2] - box[0])
        sub_box = sub_box[0], text_bbox[3], sub_box[2] + spacing, sub_box[3]

    return sub_box[1] - box[1]

def generate_game_card_back(game, card_count):
    global card_num

    card_back = resources.base.copy()

    top_line = 57 + 64
    bottom_line = card_size[1] - 120
    text_fill = 0xffffffff

    title_font = resources.get_font(128)
    dev_font = resources.get_font(64, True)
    content_font = resources.get_font(64)

    # Name
    if 'name' in game:
        txt = game['name']
        top_line += draw_text_wrapped(card_back, (120, top_line, card_size[0] - 120, bottom_line), txt,
                                      text_fill, title_font, True)
        top_line += 32

    # Developer
    if 'developers' in game:
        txt = "by "
        if len(game['developers']) == 1:
            txt += game['developers'][0]
        else:
            txt += '{}, and {}'.format(', '.join(game['developers'][:-1]), game['developers'][-1])
        top_line += draw_text_wrapped(card_back, (120, top_line, card_size[0] - 120, bottom_line), txt,
                                      text_fill, dev_font, True)

    # Top Separator
    top_line += 32
    box = (int((card_size[0] - resources.separator_top.width) / 2), int(top_line))
    card_back.paste(resources.separator_top, box, resources.separator_top)
    top_line += resources.separator_top.height
    top_line += 8

    # Rating
    if 'user_rating' in game:
        rating_image = resources.rating[max(min(game['user_rating'] - 1, 9), 0)]
        box = (int((card_size[0] - rating_image.width) / 2), bottom_line - rating_image.height)
        card_back.paste(rating_image, box, rating_image)
        bottom_line -= rating_image.height + 20

    has_info_content = False

    # Info: link
    silent_game_types = [ "Main Game", "Port", "Remaster", "Remake" ]
    if 'game_type' in game and game['game_type'] not in silent_game_types:
        top_line += 16
        txt = game['game_type']
        if 'parent_game' in game:
            txt += " for " + game['parent_game']
        card_back.paste(resources.icon_link, (130, int(top_line) + 8), resources.icon_link)
        top_line += draw_text_wrapped(card_back, (240, top_line, card_size[0] - 120, bottom_line), txt, text_fill, content_font)
        has_info_content = True
        top_line += 16

    # Info: release date
    if 'first_release_date' in game:
        top_line += 16
        txt = "Released " + datetime.strptime(game['first_release_date'], '%Y-%m-%d').strftime('%d %b %Y').lstrip('0')
        #txt = "Released " + game['first_release_date']
        card_back.paste(resources.icon_date, (130, int(top_line) + 8), resources.icon_date)
        top_line += draw_text_wrapped(card_back, (240, top_line, card_size[0] - 120, bottom_line), txt, text_fill, content_font)
        has_info_content = True
        top_line += 16

    # Info: genre
    if 'genres' in game or 'themes' in game:
        top_line += 16
        info = []
        if 'genres' in game:
            info.append(', '.join(game['genres']))
        if 'themes' in game:
            info.append(', '.join(game['themes']))
        if 'keywords' in game:
            filtered_keywords = filter_keywords(game['keywords'])
            if len(filtered_keywords) > 0:
                info.append(', '.join(filtered_keywords))
        txt = ' - '.join(info)
        card_back.paste(resources.icon_genre, (130, int(top_line) + 8), resources.icon_genre)
        top_line += draw_text_wrapped(card_back, (240, top_line, card_size[0] - 120, bottom_line), txt, text_fill, content_font)
        has_info_content = True
        top_line += 16

    if bottom_line - top_line > resources.separator_bottom.height + 70 + content_font.size:
        # Bottom Separator
        if has_info_content:
            top_line += 16
            box = (int((card_size[0] - resources.separator_bottom.width) / 2), int(top_line))
            card_back.paste(resources.separator_bottom, box, resources.separator_bottom)
            top_line += resources.separator_bottom.height + 16
            top_line += 24

        # Description
        if 'storyline' in game or 'summary' in game:
            if 'summary' in game:
                txt = game['summary']
            else:
                txt = game['storyline']
            top_line += draw_text_wrapped(card_back, (120, top_line, card_size[0] - 120, bottom_line), txt, text_fill, content_font)

    if globals.settings.invert_colors:
        card_back = ImageOps.invert(card_back)

    filename = "generated/cards/card_" + str(card_num)
    if card_count > 1:
        filename += "_to_" + str(card_num + card_count - 1)
    filename += "_zback_" + game['slug']

    save_card(card_back, filename + ".png")

def generate_game_cards(game):
    global card_num
    card_count = generate_game_cards_fronts(game)
    generate_game_card_back(game, card_count)
    card_num += card_count

def generate_cards():
    global card_num

    globals.progress_message("Generating cards")

    load_resources()

    os.makedirs(os.path.dirname("generated/cards/"), exist_ok=True)

    card_num = 1
    for game in tqdm(globals.cache.get('games', []), file=sys.stdout):
        generate_game_cards(game)
        #if card_num >= 15: break

    unload_resources()
