import os,json,re,datetime,urllib.request,urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
url=os.environ['VIDEO_URL'].strip()
u=urllib.parse.urlparse(url)
host=(u.hostname or '').lower()
if re.fullmatch(r'[A-Za-z0-9_-]{11}',url): vid=url
elif host=='youtu.be': vid=u.path.strip('/')
elif host in ('youtube.com','www.youtube.com','m.youtube.com'):
    vid=urllib.parse.parse_qs(u.query).get('v',[''])[0] if u.path=='/watch' else u.path.split('/')[2] if re.match(r'^/(shorts|live|embed)/',u.path) else ''
else: vid=''
if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid): raise SystemExit('Invalid YouTube URL')
def api(endpoint,**params):
    params['key']=os.environ['YOUTUBE_API_KEY']
    try:
        with urllib.request.urlopen('https://www.googleapis.com/youtube/v3/'+endpoint+'?'+urllib.parse.urlencode(params),timeout=30) as r: return json.load(r)['items']
    except Exception: raise RuntimeError('YouTube API request failed') from None
items=api('videos',part='snippet,statistics,contentDetails',id=vid)
if not items: raise SystemExit('Video not found')
v=items[0]; s=v['snippet']; stats=v['statistics']; duration=v['contentDetails']['duration']
c=api('channels',part='statistics',id=s['channelId'])
cs=c[0]['statistics'] if c else {}
t=s['title']+' '+s.get('description','')[:1500]
category=os.environ.get('VIDEO_CATEGORY','auto')
if category=='auto': category='女性向け' if re.search('女性向け|女性用|for women',t,re.I) else '一般向け' if re.search('[ぁ-んァ-ン]',t) else '海外'
fmt=os.environ.get('VIDEO_FORMAT','auto')
if fmt=='auto': fmt='short' if '/shorts/' in u.path or re.search(r'#shorts\b|#ショート',t,re.I) else 'long'
tags=[a for a,b in [('耳かき','耳かき|ear clean'),('囁き','囁き|ささやき|whisper'),('睡眠','睡眠|sleep'),('マッサージ','マッサージ|massage'),('オノマトペ','オノマトペ'),('タッピング','タッピング|tapping')] if re.search(b,t,re.I)]
p=Path('videos.json'); rows=json.loads(p.read_text())
row={'id':vid,'topic':'・'.join(tags) or s['title'],'title':s['title'],'views':int(stats['viewCount']) if 'viewCount' in stats else None,'category':category,'tags':tags,'researchedAt':datetime.datetime.now(ZoneInfo('Asia/Tokyo')).date().isoformat(),'publishedAt':s['publishedAt'],'channel':s['channelTitle'],'channelId':s['channelId'],'subscribers':int(cs['subscriberCount']) if not cs.get('hiddenSubscriberCount') and 'subscriberCount' in cs else None,'format':fmt,'duration':duration,'manual':True}
rows=[row]+[x for x in rows if x['id']!=vid]
p.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
print('Saved video',vid)
