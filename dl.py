#!/usr/bin/env python3
"""
Script for running a website to trigger downloading of videos from a list of youtube subscriptions
"""

import logging
from time import time, mktime
from datetime import datetime
import argparse
import sys
from glob import glob
import os
import feedparser
import yt_dlp
from flask import Flask, request, render_template

logger = logging.getLogger(__name__)

RETRY_TIME = 3600*12 # 12h of reattempts if the video wasn't processed the first time
MIN_UPLOADED_TIME = 3600*1 # Minimum time the video has to have been uploaded before attempting

app = Flask(__name__)

path = None

@app.route('/', methods = ['GET', 'POST'])
def run_website():
    if request.method == 'POST':
        videos = []
        if request.form.get('download') == 'Download':
            videos = get_videos_from_subscriptions()
            download_videos(videos)
        return f'Downloaded {len(videos)} videos'
    return render_template('control.html')

def longer_than_a_minute(info, *, incomplete):
    """Download only videos longer than a minute (or with unknown duration)"""
    duration = info.get('duration')
    if duration and duration < 60:
        return 'The video is too short'

def project_path():
    return str(os.path.dirname(os.path.realpath(__file__)))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-d',
                        '--directory',
                        default = '.',
                        help="Specify the directory to save the file")
    args = parser.parse_args()
    global path
    path = args.directory if args.directory[-1] == '/' else args.directory+'/'
    app.run(host = '0.0.0.0', debug = True)

def get_videos_from_subscriptions():
    """
    Returns a list of video urls from channels in the subscriptions.csv file stored together with
    the script. Urls to videos are only added if they were uploaded later than the time found in the
    last.txt file found together with the script. The last.txt file is also updated with the current
    time after parsing

    If no last.txt file is found, one is created and an empty list returned.
    """
    if sys.version_info[0] < 3:
        raise Exception('Must be using Python 3')


    if len(glob(f'{project_path()}/last.txt')) == 0:
        with open(f'{project_path()}/last.txt', 'w', encoding='utf8') as f:
            f.write(str(time()))
            logger.debug('Initialized a last.txt file with current timestamp.')
        return [] # No videos to download on first run

    with open(f'{project_path()}/last.txt', 'r', encoding='utf8') as f:
        content = f.read()


    previous_time = datetime.utcfromtimestamp(float(content)-RETRY_TIME)

    urls = []

    with open(f'{project_path()}/subscriptions.csv', 'r', encoding='utf8') as f:
        for row in f.read().splitlines()[1:]:
            if len(row.strip())==0:
                continue
            urls.append('https://www.youtube.com/feeds/videos.xml?channel_id='
                        f'{row.split(",")[0]}')

    videos = []
    min_upload_time_stamp = datetime.utcfromtimestamp(float(time())-MIN_UPLOADED_TIME)
    for i, url in enumerate(urls):
        logger.info('Parsing through channel '+str(i+1)+' out of '+str(len(urls)), end='\r')
        feed = feedparser.parse(url)
        for j in range(0,len(feed['items'])):

            video_upload_time = datetime.fromtimestamp(
                                        mktime(feed['items'][j]['published_parsed']))
            if min_upload_time_stamp > video_upload_time > previous_time:
                videos.append(feed['items'][j]['link'])

    ftime = time()
    with open(f'{project_path()}/last.txt', 'w', encoding='utf8') as f:
        f.write(str(ftime))

    return videos

def download_videos(videos):
    """
    Downloads videos to the path in the global path variable
    args:
        videos: List of urls
    """
    if len(videos) == 0:
        logger.info('No new video found')
    else:
        logger.info(str(len(videos))+' new videos found')
        logger.debug(f'Will save in {path}')
    ydl_opts = {
        'match_filter': longer_than_a_minute,
        'write-thumbnail': True,
        'outtmpl': f'{path}%(channel)s-%(title)s.%(ext)s',
        'format': 'bestvideo+bestaudio[ext=m4a]/bestvideo+bestaudio/best',
        'ignoreerrors': True,
        'extractor-args': 'youtube:player_client=android,web'}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download(videos)

if __name__ == '__main__':
    main()
