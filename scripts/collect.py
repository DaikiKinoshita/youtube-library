import os,json,urllib.request,urllib.parse,urllib.error,re,datetime,math,time,random
from pathlib import Path
from zoneinfo import ZoneInfo
key=os.environ['YOUTUBE_API_KEY']
now=datetime.datetime.now(datetime.timezone.utc)
cutoff=now-datetime.timedelta(days=30)
class RateLimited(RuntimeError): pass
def api(endpoint,**params):
    params['key']=key
    url='https://www.googleapis.com/youtube/v3/'+endpoint+'?'+urllib.parse.urlencode(params)
    for attempt in range(5):
        time.sleep(2)
        try:
            with urllib.request.urlopen(url,timeout=45) as r:return json.load(r)
        except urllib.error.HTTPError as e:
            try: reason=json.loads(e.read()).get('error',{}).get('errors',[{}])[0].get('reason','unknown')
            except Exception: reason='unknown'
            if reason in ('quotaExceeded','dailyLimitExceeded'):
                raise RateLimited(f'YouTube API {endpoint}: HTTP {e.code}, reason={reason}') from None
            if e.code==429 or reason in ('rateLimitExceeded','userRateLimitExceeded') or 500<=e.code<600:
                if attempt==4:
                    raise RateLimited(f'YouTube API {endpoint}: HTTP {e.code}, reason={reason}') from None
                retry=e.headers.get('Retry-After','')
                delay=max(5*2**attempt+random.random(),int(retry) if retry.isdigit() else 0)
                print(f'Retry {endpoint}: HTTP {e.code}, reason={reason}, wait={delay:.1f}s',flush=True)
                time.sleep(delay)
                continue
            raise RuntimeError(f'YouTube API {endpoint}: HTTP {e.code}, reason={reason}') from None
        except (urllib.error.URLError,TimeoutError) as e:
            if attempt==4:raise RateLimited(f'YouTube API {endpoint}: {type(e).__name__}') from None
            time.sleep(5*2**attempt)
queries={'女性向け':['女性向け ASMR 男性','女性向け ASMR 耳かき','女性向け ASMR 囁き','女性向け ASMR 睡眠','女性向け ASMR オノマトペ','女性向け ASMR マッサージ'],'一般向け':['ASMR 耳かき 睡眠','ASMR オノマトペ','ASMR シャンプー','ASMR タッピング','ASMR マッサージ'],'海外':['male ASMR for women sleep','male ASMR whisper ear cleaning','ASMR sleep triggers','ASMR ear cleaning no talking']}
ids={}
partial=False
try:
    for cat,qs in queries.items():
        for q in qs:
            result=api('search',part='snippet',type='video',q=q,order='viewCount',maxResults=50,publishedAfter=cutoff.isoformat().replace('+00:00','Z'),relevanceLanguage='en' if cat=='海外' else 'ja',safeSearch='strict')
            for item in result.get('items',[]):ids.setdefault(item['id']['videoId'],set()).add(cat)
            if q in ['女性向け ASMR 耳かき','女性向け ASMR オノマトペ','ASMR オノマトペ','ASMR マッサージ','ASMR sleep triggers','ASMR ear cleaning no talking']:
                result=api('search',part='snippet',type='video',q=q+' shorts',order='viewCount',maxResults=50,publishedAfter=cutoff.isoformat().replace('+00:00','Z'),safeSearch='strict',videoDuration='short')
                for item in result.get('items',[]):ids.setdefault(item['id']['videoId'],set()).add(cat)
except RateLimited as e:
    partial=True
    print('Partial search:',e,flush=True)
    if not ids:raise
def batches(xs):
    xs=list(xs)
    for i in range(0,len(xs),50):yield ','.join(xs[i:i+50])
videos=[]
try:
    for batch in batches(ids):videos+=api('videos',part='snippet,statistics,contentDetails',id=batch).get('items',[])
except RateLimited as e:
    partial=True
    print('Partial video details:',e,flush=True)
    if not videos:raise
channels={}
try:
    for batch in batches(sorted({v['snippet']['channelId'] for v in videos})):
        for c in api('channels',part='statistics',id=batch).get('items',[]):channels[c['id']]=int(c['statistics'].get('subscriberCount',0))
except RateLimited as e:
    partial=True
    print('Partial channel details:',e,flush=True)
groups={c:[] for c in queries}
for v in videos:
    s=v['snippet']; title=s['title']; desc=s.get('description',''); t=(title+' '+desc[:1500]).lower()
    if re.search(r'男性向け|男性用|彼女ボイス|for men|girlfriend roleplay|r18|18禁|nsfw',t):continue
    if re.search(r'シチュエーションボイス|シチュボ|台本|ヤンデレ|監禁|寸劇|audio drama|boyfriend roleplay|girlfriend roleplay',title,re.I):continue
    if not re.search(r'耳かき|耳掃除|オノマトペ|マッサージ|囁き|ささやき|タッピング|スクラッチ|シャンプー|ブラッシング|とんとん|吐息|ハンドサウンド|ear clean|ear pick|whisper|massage|tapping|scratching|shampoo|brushing|trigger|hand sound|mouth sound',title,re.I):continue
    duration=v['contentDetails'].get('duration','')
    m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',duration)
    if not m:continue
    h,mi,se=(int(x or 0) for x in m.groups())
    seconds=h*3600+mi*60+se
    if seconds<=180:
        if not re.search(r'#shorts\b|#ショート|youtube\.com/shorts/',title+' '+desc,re.I):continue
        fmt='short'
    else:fmt='long'
    if v['contentDetails'].get('contentRating',{}).get('ytRating')=='ytAgeRestricted':continue
    if 'viewCount' not in v['statistics']:continue
    published=datetime.datetime.fromisoformat(s['publishedAt'].replace('Z','+00:00'))
    if published<cutoff:continue
    views=int(v['statistics']['viewCount']); age=max(1,(now-published).total_seconds()/86400)
    if views<100:continue
    female=bool(re.search(r'女性向け|女性用|for women|for girls|boyfriend roleplay',t))
    japanese=bool(re.search(r'[ぁ-んァ-ン]',title))
    if japanese and female:cat='女性向け'
    elif not japanese and '海外' in ids[v['id']]:cat='海外'
    elif japanese and not female and '一般向け' in ids[v['id']] and not re.search(r'彼女|彼氏|シチュエーション|恋人|添い寝ボイス',title):cat='一般向け'
    else:continue
    if not re.search(r'asmr|耳かき|囁き|ささやき|睡眠導入',t):continue
    tags=[a for a,b in [('耳かき','耳かき|ear clean'),('囁き','囁き|ささやき|whisper'),('睡眠','睡眠|sleep'),('マッサージ','マッサージ|massage'),('オノマトペ','オノマトペ'),('シャンプー','シャンプー|shampoo'),('タッピング','タッピング|tapping'),('添い寝','添い寝|cuddle')] if re.search(b,t)]
    subs=channels.get(s['channelId'],0)
    score=math.log1p(views/age)+(0.5*math.log1p(views/max(100,subs)) if subs else 0)
    groups[cat].append((score,{'id':v['id'],'topic':'・'.join(tags) or title,'title':title,'views':views,'category':cat,'tags':tags,'researchedAt':now.astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat(),'publishedAt':s['publishedAt'],'channel':s['channelTitle'],'channelId':s['channelId'],'format':fmt,'subscribers':subs}))
p=Path('videos.json'); old=json.loads(p.read_text()); existing={v['id']:v for v in old}
counts={}
for fmt,limits in [('long',[('女性向け',6),('一般向け',4),('海外',2)]),('short',[('女性向け',1),('一般向け',1),('海外',1)])]:
    for cat,limit in limits:
        added=0
        for score,v in sorted(groups[cat],key=lambda x:x[0],reverse=True):
            cid=v['channelId']
            if v['id'] in existing or v['format']!=fmt or counts.get(cid,0)>=2:continue
            existing[v['id']]=v;added+=1
            counts[cid]=counts.get(cid,0)+1
            if added>=limit:break
        print(cat,fmt,added,'/',limit)
p.write_text(json.dumps(list(existing.values()),ensure_ascii=False,indent=2)+'\n')
print('Added:',len(existing)-len(old),'partial:',partial,flush=True)
if partial and len(existing)==len(old):raise RuntimeError('Collection incomplete; no new verified videos')
