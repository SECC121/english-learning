import asyncio, base64, json, math, pathlib, re, subprocess, tempfile, textwrap, wave
from contextlib import closing
import edge_tts
ROOT=pathlib.Path.cwd()
out=ROOT/'story-output';out.mkdir(exist_ok=True)
idx=(ROOT/'index.html').read_text(encoding='utf-8')
pattern=r'const teaEggStoryData=(\[.*?\]); // TEA_EGGS_TIMINGS'
m=re.search(pattern,idx)
if not m:raise SystemExit('story rows not found')
rows=json.loads(m.group(1));assert len(rows)==21
title="Grandma's Famous Tea Eggs"
texts=[title]+[r[0] for r in rows]
tmp=out/'work';tmp.mkdir(exist_ok=True)
limit=asyncio.Semaphore(3)
async def generate(i,txt):
    dest=tmp/f'{i:02}.mp3'
    async with limit:
        for attempt in range(3):
            try:
                await asyncio.wait_for(edge_tts.Communicate(txt,'en-US-AriaNeural',rate='-15%').save(str(dest)),timeout=90)
                if dest.stat().st_size<200:raise RuntimeError('empty audio')
                break
            except Exception:
                dest.unlink(missing_ok=True)
                if attempt==2:raise
                await asyncio.sleep(4*(attempt+1))
    print(f'Audio ready {i+1}/{len(texts)}',flush=True)
async def main():
    await asyncio.gather(*(generate(i,x) for i,x in enumerate(texts)))
asyncio.run(main())
def run(cmd):subprocess.run(cmd,check=True)
for i in range(len(texts)):
    run(['ffmpeg','-v','error','-y','-i',str(tmp/f'{i:02}.mp3'),'-ar','24000','-ac','1','-c:a','pcm_s16le',str(tmp/f'{i:02}.wav')])
sr=24000;gap=int(.30*sr);pos=0;timings=[]
with wave.open(str(tmp/'joined.wav'),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr)
    w.writeframes(b'\x00\x00'*int(.30*sr));pos+=int(.30*sr)
    for i in range(len(texts)):
        with closing(wave.open(str(tmp/f'{i:02}.wav'),'rb')) as r:
            assert r.getframerate()==sr and r.getnchannels()==1
            n=r.getnframes();data=r.readframes(n)
        start=pos/sr;w.writeframes(data);pos+=n;end=pos/sr
        if i:timings.append([rows[i-1][0],rows[i-1][1],round(start,3),round(end,3)])
        w.writeframes(b'\x00\x00'*gap);pos+=gap
    w.writeframes(b'\x00\x00'*int(.5*sr));pos+=int(.5*sr)
duration=pos/sr
assert len(timings)==len(rows) and 30<duration<300
run(['ffmpeg','-v','error','-y','-i',str(tmp/'joined.wav'),'-c:a','libmp3lame','-q:a','2',str(out/'story-tea-eggs.mp3')])
idx=re.sub(pattern,lambda _: 'const teaEggStoryData='+json.dumps(timings,ensure_ascii=False,separators=(',',':'))+'; // TEA_EGGS_TIMINGS',idx,count=1)
(out/'index.html').write_text(idx,encoding='utf-8')
(tmp/'hero.jpg').write_bytes(base64.b64decode((ROOT/'tea-eggs-source.b64').read_text().strip()))
# Static hero image of the tea eggs, plus synced paragraphs in the familiar portrait reading video.
# Subtitle styles are sized for mobile and large-print reading.
header=r"""[Script Info]
ScriptType: v4.00+
PlayResX: 540
PlayResY: 960
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Brand,Noto Sans CJK SC,30,&H00FFFFFF,&H00FFFFFF,&H002F2710,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,20,20,0,1
Style: Main,DejaVu Sans,28,&H0097EFFF,&H0097EFFF,&H00111111,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,20,20,0,1
Style: CN,Noto Sans CJK SC,30,&H00FFFFFF,&H00FFFFFF,&H00111111,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,20,20,0,1
Style: EN,DejaVu Sans,30,&H0097EFFF,&H0097EFFF,&H00111111,&H00000000,0,0,0,0,100,100,0,0,1,0,0,8,20,20,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
def stamp(t):
    c=round(t*100);return f'{c//360000}:{(c//6000)%60:02}:{(c//100)%60:02}.{c%100:02}'
def ev(a,b,style,txt,y):
    return f'Dialogue: 0,{stamp(a)},{stamp(b)},{style},,0,0,0,,{{\\an8\\pos(270,{y})}}{txt}\n'
def wrapen(text):return r'\N'.join(textwrap.wrap(text,width=32,break_long_words=False,break_on_hyphens=False))
def wrapzh(text,n=16):
    if len(text)<=n:return text
    chunks=[]
    while len(text)>n:
        k=n
        candidates=[i+1 for i in range(n-5,n) if text[i] in '，。；！？：']
        if candidates:k=candidates[-1]
        elif text[k:k+1] in '，。；！？：':k+=1
        chunks.append(text[:k]);text=text[k:]
    chunks.append(text)
    return r'\N'.join(chunks)
events=[ev(0,duration,'Brand','古稀海外学英语',19),ev(0,duration,'Main',title,66),ev(0,duration,'CN','姨婆的招牌茶叶蛋',110)]
events.append(ev(0,timings[0][2],'EN',title,675));events.append(ev(0,timings[0][2],'CN','姨婆的招牌茶叶蛋',725))
for i,(en,zh,start,end) in enumerate(timings):
    b=timings[i+1][2] if i+1<len(timings) else duration
    et=wrapen(en);ct=wrapzh(zh);ec=et.count(r'\N')+1;cc=ct.count(r'\N')+1
    height=ec*40+cc*42+20
    y=604+max(0,(335-height)//2)
    events.append(ev(start,b,'EN',et,y))
    events.append(ev(start,b,'CN',ct,y+ec*40+14))
ass=tmp/'captions.ass';ass.write_text(header+''.join(events),encoding='utf8')
vf=f"scale=540:432:force_original_aspect_ratio=increase,crop=540:432,pad=540:960:0:155:color=0x103333,drawbox=x=0:y=587:w=540:h=3:color=0xD8B85A:t=fill,setsar=1,ass={ass}"
run(['ffmpeg','-v','error','-y','-loop','1','-framerate','24','-i',str(tmp/'hero.jpg'),'-i',str(out/'story-tea-eggs.mp3'),'-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','22','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','-shortest',str(out/'story-tea-eggs.mp4')])
run(['ffmpeg','-v','error','-y','-ss','1','-i',str(out/'story-tea-eggs.mp4'),'-frames:v','1','-q:v','3',str(out/'story-tea-eggs-poster.jpg')])
for name in ['story-tea-eggs.mp3','story-tea-eggs.mp4','story-tea-eggs-poster.jpg','index.html']:
    assert (out/name).stat().st_size>500
print(f'Complete: {len(rows)} readings, {duration:.2f} seconds',flush=True)
