"""Storycut • frame analysis, sequencing and interchange."""
import av, numpy as np
import math, json, io, base64, re, csv
import local_models
from fractions import Fraction as F
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image

STYLES = {
 'Cinematic': ([4.8,3.2,2.4,5.2], [.13,.38,.69,.11], 'Open wide. Cut on movement and hold the last frame longer. Try cool shadows with warm highlights.'),
 'Film': ([5.8,4.8,3.6,6], [.22,.29,.46,.19], 'Keep actions in sequence. Let ambient sound lead across a cut. Try natural skin tones and soft highlight roll-off.'),
 'Vintage': ([2.6,1.9,2.2,3.7], [.25,.55,.39,.14], 'Alternate fleeting details with a lingering memory. Try lifted blacks, muted greens and a warmer balance.')
}
ROUTES=['Build to a reveal','Start with action','Follow the day']
THEMES=[
 (['college','campus','graduat','friends','farewell'],['We kept saying we had time.','This is the part I miss.','It was an ordinary day together.'],'I never knew which goodbye would be the last one.'),
 (['travel','journey','trip','road','mountain'],['I thought I was going for the view.','I would take that road again.','We left with a map and too many plans.'],'The best parts happened between stops.'),
 (['football','match','soccer','training'],['It starts before the whistle.','Watch the second before it happens.','First the warmup. Then the waiting.'],'One moment makes all those hours worth it.'),
 (['city','street','night'],['The streets change after dark.','The city never really pauses.','I took the long way home.'],'For once, I was in no hurry to get home.'),
 (['sea','ocean','beach'],['We came down to the water.','Listen to what the tide leaves behind.','At first we counted the waves.'],'Somewhere along the shore we lost track of time.')]
def jpeg(im):
    b=io.BytesIO()
    im.save(b,'JPEG',quality=80)
    return base64.b64encode(b.getvalue()).decode()
def tcframes(tc,fps):
    if not tc: return 0
    h,m,s,f=map(int,re.split('[:;]',tc))
    rate=round(fps)
    drop=round(rate*.0666667) if ';' in tc else 0
    return ((h*60+m)*60+s)*rate+f-drop*(h*54+m-m//10)
def scan(path,notify=lambda msg:None):
    samples=[]
    with av.open(str(path)) as c:
        v=c.streams.video[0]
        fps=F(v.guessed_rate or v.average_rate or 30).limit_denominator(100000)
        if fps<1 or fps>240: raise ValueError('Unusual frame rate. Convert to constant frame rate first.')
        a=next(iter(c.streams.audio),None)
        info=dict(path=str(Path(path).resolve()),fps=str(fps),width=v.codec_context.width,height=v.codec_context.height,
                  audio=a.channels if a else 0,tc=tcframes(v.metadata.get('timecode',c.metadata.get('timecode')),fps))
        v.codec_context.thread_type='AUTO'
        prev=None
        for n,frame in enumerate(c.decode(v)):
            if n%max(1,round(float(fps)*.4)): continue
            t=n/float(fps)
            if len(samples)%12==0: notify(f'{Path(path).name}  ·  {int(t)}s scanned')
            img=frame.reformat(width=320,height=180,format='rgb24').to_image()
            if frame.rotation: img=img.rotate(frame.rotation,expand=True)
            img=img.resize((min(360,max(60,round(180*v.codec_context.width/v.codec_context.height))),180)) if frame.rotation%180==0 else img.resize((max(60,round(180*v.codec_context.height/v.codec_context.width)),180))
            rgb=np.asarray(img.resize((96,54)),dtype=float)
            grey=rgb.mean(axis=2)
            lum=grey.mean()/255
            sharp=min(1,np.abs(np.diff(grey,axis=1)).mean()/10)
            diff=0 if prev is None else np.abs(rgb-prev).mean()/255
            hist=np.histogramdd(rgb.reshape(-1,3),bins=5,range=[(0,256)]*3)[0]/grey.size
            boundary=prev is not None and diff>.13 and np.abs(hist-oldhist).sum()>.88
            quality=.55*sharp+.45*(1-abs(lum-.5)*2)
            samples.append((t,boundary,quality,min(1,diff*6) if not boundary else 0,lum,jpeg(img)))
            prev,oldhist=rgb,hist
        if not samples: raise ValueError('No decodable frames')
        info['frames']=n+1
        duration=(n+1)/float(fps)
        if v.duration and abs(duration-float(v.duration*v.time_base))>max(.12,duration*.002):
            raise ValueError('Unstable frame rate or missing frames. Convert to constant frame rate.')
    bounds=[0]+[i for i,s in enumerate(samples) if s[1]]+[len(samples)]
    shots=[]
    for lo,hi in zip(bounds,bounds[1:]):
        end=samples[hi][0] if hi<len(samples) else duration
        start=samples[lo][0]
        for group in np.array_split(np.arange(lo,hi),max(1,math.ceil((end-start)/7))):
            part=[samples[i] for i in group]
            stop=samples[group[-1]+1][0] if group[-1]+1<hi else end
            if stop-part[0][0]<.24: continue
            q,m,l=map(float,np.mean([p[2:5] for p in part],axis=0))
            label=('Low light' if l<.32 else 'Bright' if l>.65 else 'Midtone')+' · '+('active' if m>.45 else 'gentle motion' if m>.14 else 'still')
            shots.append(dict(start=round(part[0][0]*fps),end=round(stop*fps),quality=q,motion=m,light=l,
                              thumb=part[len(part)//2][-1],label=label,fit=.5))
    if not shots: raise ValueError('No usable sections longer than 0.24 seconds')
    return info,shots

def ask(model, prompt, images=()):
    return local_models.generate(model, prompt, images,
                                 output=local_models.SHOT if images else local_models.SCRIPT)

def preview(path):
    """Read a single source frame for the bin without running a full scan."""
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        frame = next(container.decode(stream))
        width = min(320, frame.width)
        image = frame.reformat(width=width, height=max(1,round(width*frame.height/frame.width)),
                               format='rgb24').to_image()
        if frame.rotation:
            image = image.rotate(frame.rotation, expand=True)
        image.thumbnail((320,180))
        duration = stream.duration * stream.time_base if stream.duration else (container.duration or 0)/av.time_base
        return dict(thumb=jpeg(image), seconds=round(float(duration),2))

def analyze_shots(shots, model, style, idea, notify, vision_cache):
    # Keep the raw scan immutable so a failed request cannot leak partial AI labels.
    results = []
    for i, shot in enumerate(shots):
        notify(f'Local vision · {model["name"] if model else "Ollama"} · shot {i+1} of {len(shots)}')
        key = ((model or {}).get('name'), (model or {}).get('digest'), style, idea, shot['thumb'])
        if vision_cache is not None and key in vision_cache:
            results.append(vision_cache[key])
            continue
        result = ask(model, 'Describe the visible action and setting in up to 12 words. '
                     'Score relevance to this creative brief from 0 to 1. '
                     'Return JSON {"caption":"...","fit":0.5}. Brief: '+style+' '+idea, [shot['thumb']])
        caption = result.get('caption')
        fit = float(result.get('fit', 'nan'))
        if not isinstance(caption, str) or not caption.strip() or not math.isfinite(fit):
            raise ValueError('Invalid shot description or relevance score.')
        entry = (caption.strip()[:120], max(0,min(1,fit)))
        results.append(entry)
        if vision_cache is not None:
            vision_cache[key] = entry
            if len(vision_cache) > 4096:
                del vision_cache[next(iter(vision_cache))]
    for shot, (label, fit) in zip(shots, results):
        shot.update(label=label, fit=fit)

def prepare(paths,idea,style,seconds,ai,notify=lambda m:None,cached=None,model=None,vision_cache=None):
    media=[]; shots=[]; warnings=[]
    for index,path in enumerate(paths):
        notify(f'Reading clip {index+1} of {len(paths)} · {Path(path).name}')
        try:
            stat=Path(path).stat()
            signature=(stat.st_size,stat.st_mtime_ns)
            if cached is not None and path in cached and cached[path][0]==signature:
                _,meta,parts=cached[path]
            else:
                meta,parts=scan(path,notify)
                if cached is not None: cached[path]=signature,meta,parts
            shots.extend(dict(s,source=len(media)) for s in parts)
            media.append(meta)
        except (ValueError,IndexError,OSError,av.error.FFmpegError) as e:
            warnings.append(f'{Path(path).name} skipped ({e})')
    if not shots: raise ValueError('No usable clips. '+' '.join(warnings))
    d=dict(media=media,shots=shots,style=style,idea=idea,seconds=seconds,warnings=warnings,ai=False)
    d['model']=model['name'] if model else None
    if ai:
        try:
            analyze_shots(shots,model,style,idea,notify,vision_cache)
            d['ai']=True
        except (ValueError, OSError, KeyError, TypeError) as e:
            warnings.append('Vision unavailable. Using visual analysis and templates. '+str(e)[:160])
    d['scripts']=[]
    d['script_ai']=[]
    d['plans']=[]
    for route,name in enumerate(ROUTES):
        notify(f'Arranging cut {route+1} of {len(ROUTES)}')
        cuts=plan(d,route,notify)
        d['plans'].append(cuts)
        selected=[shots[c['id']] for c in cuts]
        energy=max(s['motion'] for s in selected)
        focus='the rush' if energy>.45 else 'the quiet'
        mood='the glow' if selected[-1]['light']>.6 else 'the shadows' if selected[-1]['light']<.32 else 'the little details'
        scripts=[
          ['At first, it felt ordinary.',f'Then I noticed {focus}.',f'What stayed with me was {mood}.'],
          [f'I still remember {focus}.','But rewind a little.',f'It started with {mood}.'],
          ['We had no plan for the day.',f'Somewhere in {focus}, time slipped away.','I wish we could stay a little longer.']]
        lines=scripts[route]
        theme=idea.lower()+' '+' '.join(Path(media[s['source']]['path']).stem.lower() for s in selected)
        for words,starts,ending in THEMES:
            if any(w in theme for w in words):
                lines[0]=starts[route]
                lines[2]=ending
                break
        else:
            if idea and len(idea.split())<=10: lines[0]=idea
        if seconds<8:lines=[idea or [f'Inside {focus}.',f'Remember {mood}?','One day, kept.'][route]]
        written=False
        if d['ai']:
            notify(f'Writing script {route+1} of 3')
            try:
                description=' | '.join(s['label'] for s in selected)[:3200]
                limit=max(3,int(sum(c["length"] for c in cuts)/15))
                r=ask(model,f'Write a short {style} voiceover in English. Story arc: {name}. '
                      f'Brief: {idea}. Ordered shots: {description}. '
                      'Use concrete details from the shots. Do not invent people, places or events. '
                      f'Maximum {limit} words total. Return JSON {{"lines":["..."]}} with 1 to 4 short sentences.')
                if not isinstance(r.get('lines'),list) or not r['lines'] or not all(
                    isinstance(line,str) and line.strip() for line in r['lines']):
                    raise ValueError('Empty or invalid script')
                lines=[line.strip() for line in r['lines'][:4]]
                written=True
            except (ValueError, OSError, KeyError, TypeError) as e:
                warnings.append('Script fallback for '+name+' ('+str(e)[:90]+')')
        d['script_ai'].append(written)
        d['scripts'].append('\n'.join(lines))
    return d

def plan(d,route,notify=None):
    pace,energy,_=STYLES[d['style']]
    shots=d['shots']; media=d['media']
    available={i:s['start'] for i,s in enumerate(shots)}
    def capacity(i):
        return int((shots[i]['end']-available[i])*30/F(media[shots[i]['source']]['fps']))
    target=d['seconds']*30
    cuts=[]; out=0; last=-1; lastid=-1
    keys=set(re.findall(r'\w{3,}',d['idea'].lower()))
    base=[]
    for s in shots:
        tokens=set(re.findall(r'\w{3,}',(Path(media[s['source']]['path']).stem.replace('_',' ')+' '+s['label']).lower()))
        base.append(s['quality']*.65+s['fit']+bool(keys&tokens)*.55)
    caps={i:capacity(i) for i in available}
    while out<target:
        if notify and len(cuts)%100==99:
            notify(f'Arranging cut {route+1} · {len(cuts)} shots')
        phase=min(3,int(out*4/target))
        want=round(pace[phase]*30)
        if route==1 and not cuts:want=min(60,want)
        if target-out<1.4*want:want=target-out
        desired=energy[phase] if route!=1 else [.85,.24,.53,.12][phase]
        def score(i):
            s=shots[i]
            rank=(base[i]-abs(s['motion']-desired)*.77
                - (s['source']==last)*.32-(i==lastid)*.3 + .5*min(1,caps[i]/want))
            if d['style']=='Vintage':rank+=s['light']*.22
            if route==2:rank-=.45*abs(i/len(shots)-out/target)
            return (0,rank)
        valid=[i for i in available if caps[i]>0]
        if not valid:break
        i=max(valid,key=score); s=shots[i];last=s['source'];lastid=i
        length=min(want,capacity(i),target-out)
        if 0<capacity(i)-length<18:length=min(capacity(i),target-out)
        cuts.append(dict(id=i,offset=out,length=length,start=available[i]))
        available[i]+=math.ceil(length*F(media[last]['fps'])/30)
        caps[i]=capacity(i)
        if caps[i]<=0:del available[i]
        out+=length
    if route==2 or (d['style']=='Film' and route==0):
        cuts.sort(key=lambda c:(c['id'],c['start']))
        pos=0
        for c in cuts:
            c['offset']=pos
            pos+=c['length']
    return cuts

def seconds(value):
    return str(F(value))+'s'
def stamp(frame):
    ms=round(frame*1000/30)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
def export(d,route,order,script,folder):
    if type(route)!=int or not 0<=route<len(ROUTES):raise ValueError('Choose a story structure')
    cuts=d['plans'][route]
    if not order or len(set(order))!=len(order) or not all(type(i)==int and 0<=i<len(cuts) for i in order):raise ValueError('Invalid shot list')
    cuts=[cuts[i].copy() for i in order]
    media=d['media']; shots=d['shots']
    total=sum(c['length'] for c in cuts)
    sub=ET.SubElement
    root=ET.Element('fcpxml',version='1.10')
    res=sub(root,'resources')
    sub(res,'format',id='r1',name='FFVideoFormat1080p30',frameDuration='1/30s',width='1920',height='1080')
    for i in sorted(set(shots[c['id']]['source'] for c in cuts)):
        m=media[i]; fps=F(m['fps']); p=Path(m['path'])
        if not p.is_file(): raise ValueError('Missing clip '+str(p))
        fmt='r'+str(2*i+2)
        sub(res,'format',id=fmt,frameDuration=seconds(1/fps),width=str(m['width']),height=str(m['height']))
        a=sub(res,'asset',id='r'+str(2*i+3),name=p.name,start=seconds(m['tc']/fps),
              duration=seconds(m['frames']/fps),hasVideo='1',format=fmt)
        if m['audio']:a.attrib.update(hasAudio='1',audioSources='1',audioChannels=str(m['audio']))
        sub(a,'media-rep',kind='original-media',src=p.as_uri())
    project=sub(sub(sub(root,'library'),'event',name='Storycut'),'project',name=folder.name)
    seq=sub(project,'sequence',format='r1',duration=seconds(F(total,30)),tcStart='0s',tcFormat='NDF')
    spine=sub(seq,'spine')
    offset=0;rows=[]
    for j,c in enumerate(cuts):
        c['offset']=offset
        s=shots[c['id']];i=s['source'];m=media[i];fps=F(m['fps'])
        sub(spine,'asset-clip',name=Path(m['path']).name,ref='r'+str(2*i+3),offset=seconds(F(offset,30)),
            start=seconds((m['tc']+c['start'])/fps),duration=seconds(F(c['length'],30)))
        tip='Establish the setting' if j==0 else 'Leave a breath before the ending' if j==len(cuts)-1 else 'Cut on the action' if s['motion']>.45 else 'Try an audio lead into this shot'
        rows.append([stamp(offset),m['path'],c['start'],c['length'],s['label'],tip])
        offset+=c['length']
    ET.indent(root)
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'Rough cut.fcpxml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n'+ET.tostring(root,encoding='unicode'),encoding='utf8')
    (folder/'Direction.txt').write_text(f"{d['style']} / {ROUTES[route]} / {total/30:.2f}s\n{d['idea']}\n\n{script}\n\n{STYLES[d['style']][2]}\n"+'\n'.join(d['warnings']),encoding='utf8')
    with (folder/'Shot list.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['Timeline','Source','In frame','Duration at 30fps','Observation','Suggestion'])
        writer.writerows([("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for v in row] for row in rows)
    lines=[s.strip() for s in script.splitlines() if s.strip()]
    if lines:
        if len(lines)>total:lines=[' '.join(lines)]
        weights=[len(s.split()) for s in lines]
        bounds=[round(total*sum(weights[:i])/sum(weights)) for i in range(len(lines)+1)]
        (folder/'Voiceover.srt').write_text('\n\n'.join(f'{i+1}\n{stamp(bounds[i])} --> {stamp(bounds[i+1])}\n{s}' for i,s in enumerate(lines)),encoding='utf8')
    (folder/'Analysis.json').write_text(json.dumps(dict(model=d["model"],vision_success=d["ai"],
        script_ai=d['script_ai'],warnings=d['warnings'],media=media,
        shots=[{k:v for k,v in s.items() if k!='thumb'} for s in shots],
        scripts=d['scripts'],selected_script=script,route=ROUTES[route],selection=cuts),indent=2),encoding='utf8')
    # The user runs this single line inside Resolve. No external automation server.
    path_literal=json.dumps((folder/'Rough cut.fcpxml').resolve().as_posix(),ensure_ascii=False)
    lua=('local p=assert(resolve:GetProjectManager():GetCurrentProject(),"Open a project first") '
         'local t=assert(p:GetMediaPool():ImportTimelineFromFile('+path_literal+
         ',{importSourceClips=true}),"Import failed. Try File > Import > Timeline") '
         'p:SetCurrentTimeline(t) print(t:GetName())')
    (folder/'Import into Resolve.txt').write_text(lua,encoding='utf8')
