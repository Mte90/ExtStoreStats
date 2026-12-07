#!/usr/bin/python3
import requests
import json
import time
import os.path
import re
import sys
import configparser

# Load configuration
config = configparser.RawConfigParser()
path = os.path.dirname(sys.argv[0]) + '/'
if path == '/':
    path = './'
config.read_file(open(path + 'config.ini'))
list_ext = config.get('Extension', 'list').split(",")

today = time.strftime("%Y-%m-%d")
html = '<html><head><title>ExtStoreStats</title></head><body>'

def extract_store_data(text):
    match = re.search(r"AF_initDataCallback\(\{key: 'ds:0'", text)
    if match is None:
        return None
    start = text.find('data:[', match.end())
    if start == -1:
        return None
    start = text.index('[', start)
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        char = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == '[':
            depth += 1
        elif char == ']':
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    return None

def google_download(gc_ext):
    r = requests.get('https://chromewebstore.google.com/detail/%s' % gc_ext, headers = {
                'X-Requested-With': 'XMLHttpRequest',
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_13_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/105.0.3325.181 Safari/547.36',
                'Accept': '*/*',
                'Connection': 'keep-alive',
                'Pragma': 'no-cache',
                'Cache-Control': 'no-cache'
            }, cookies = { 'SOCS': 'CAISHAgBEhJnd3NfMjAyMzA4MTAtMF9SQzIaAmVuIAEaBgiA_LyaBg' })
    # The page is served in variants: only some render the "N users" text, but
    # all of them embed the item data as a JSON blob in the ds:0
    # AF_initDataCallback script. The queried item's user count is at index 14.
    ext_id = gc_ext.rsplit('/', 1)[-1]
    data = extract_store_data(r.text)
    if data is not None:
        for item in data:
            if isinstance(item, list) and len(item) > 14 and item[0] == ext_id:
                return int(item[14])
    match = re.search(r'([\d,]+)\s*\+?\s*users', r.text)
    if match is not None:
        return int(match.group(1).replace(',', ''))
    raise RuntimeError('Chrome Web Store user count not found for %s (page layout changed?)' % gc_ext)

for ext in list_ext:
    ext = ext.strip()
    ff_ext = config.get(ext, 'firefox')
    gc_ext = config.get(ext, 'chrome')
    generate_json = True

    data = [[], [], []]
    if os.path.isfile(path + 'data/' + ff_ext + '.json'):
        with open(path + 'data/' + ff_ext + '.json') as data_file:
            data = json.load(data_file)
            if data[0][-1]['date'] == today:
                print('%s already processed, skip to another extension!' % ff_ext)
                generate_json = False

    if generate_json is True:
        print('Addons Mozilla Extension Gathering for: %s' % ff_ext)

        r = requests.get('https://addons.mozilla.org/api/v3/addons/addon/%s/' % ff_ext)
        firefox = json.loads(r.text)
        ff_download = int(firefox['average_daily_users'])

        data[0].append({'date': today, 'value': ff_download})

        print('Firefox Downloads: %s' % ff_download)

        gc_download = 0
        if gc_ext != '':
            print('Google Web Store Extension Gathering for: %s' % gc_ext)

            gc_download = google_download(gc_ext)
            print('Chrome Downloads: %s' % gc_download)

        data[1].append({'date': today, 'value': gc_download})

        total = ff_download + gc_download
        data[2].append({'date': today, 'value': total})

        print('Total Downloads: %s' % str(total))

        archive = open(path + 'data/' + ff_ext + '.json', 'w')
        archive.write(json.dumps(data, indent=4, sort_keys=True))
        archive.close()

    with open(path + 'template.html') as template:
        template = str(template.read()).replace('[-]', ff_ext)
        template = template.replace('[/]', ff_ext.title())
        save_template = open(path + 'data/' + ff_ext + '.html', 'w')
        save_template.write(template)
        save_template.close()

    html = html + '<a href="' + ff_ext + '.html" target="_blank">'
    html = html + ff_ext.title() + '</a><br>'

html = html + '</body></html>'
index = open(path + 'data/index.html', 'w')
index.write(html)
index.close()
