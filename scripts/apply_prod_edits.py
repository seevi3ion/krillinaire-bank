"""Apply owner-authored Prod edits as a single immutable bank publication.

Run by the dashboard-only workflow. Planning validates the entire request before
writing question data; failed requests produce only a readable status record.
"""
from __future__ import annotations
import copy, gzip, hashlib, json, re, sys, math
from pathlib import Path
from datetime import datetime, timezone

CATEGORIES = {'general','cinema','music','gaming','geography','science','sports','history','words','food-brands'}
LEGACY_CAT_MAP = {'food':'food-brands','brands':'food-brands','daily':'general','staged':'general','prod':'general','uncategorized':'general'}
TIERS = ['plankton','tooclever','schooler','rare','deepcut','krillion']
COMPILED = {'dataset','shard','answerCount','minimumAnswers','tierCounts'}
IDENTITY = ('id','creationNumber','historyKey')

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

def read(path):
    return json.loads(Path(path).read_bytes())

def git_sha(path):
    if not path.exists(): return None
    b = path.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()

def safe_id(qid):
    if not isinstance(qid,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,179}',qid):
        raise ValueError('Invalid question ID')
    return qid

def load_full(root, qid, manifest, revision_dir):
    path = root/'source/questions'/f'{safe_id(qid)}.json'
    if path.exists(): return read(path)
    q = next((q for q in manifest['questions']+manifest['archiveQuestions'] if q['id']==qid),None)
    if q is None: raise ValueError(f'Question is no longer in Prod: {qid}')
    def payload(ref):
        b=(revision_dir/ref['path']).read_bytes()
        if hashlib.sha256(b).hexdigest()!=ref['sha256']: raise ValueError('Answer data checksum mismatch')
        return json.loads(gzip.decompress(b))
    rows=payload(manifest['datasets'][q['dataset']]);shard=payload(q['shard'])
    raw={k:copy.deepcopy(v) for k,v in q.items() if k not in COMPILED}
    members=shard.get('members',list(range(len(rows)))); tier_list=[]
    for tier in TIERS: tier_list += [tier]*int(q.get('tierCounts',{}).get(tier,0))
    if len(tier_list)!=len(members) and not shard.get('tiers'):
        raise ValueError('This legacy question needs explicit answer tiers before it can be edited')
    answers=[]
    for rank,index in enumerate(members):
        row=rows[index];key=str(index)
        tier=shard.get('tiers',{}).get(key,tier_list[rank] if rank<len(tier_list) else 'deepcut')
        a={'id':row[0],'text':row[1],'aliases':row[2] or [],'source':row[3], 'score':row[4], 'tier':tier}
        if key in shard.get('krillion',{}): a['tier']='krillion';a['note']=shard['krillion'][key]
        elif index in shard.get('tooclever',[]): a['tier']='tooclever'
        answers.append(a)
    raw['answers']=answers
    return raw

def validate_question(raw,qid,old=None,publish=True):
    if not isinstance(raw,dict) or raw.get('id')!=qid: raise ValueError('Question ID cannot change')
    if old:
        for key in IDENTITY:
            if key in old and raw.get(key)!=old[key]: raise ValueError(f'{key} cannot change')
    if not isinstance(raw.get('prompt'),str) or not 1<=len(raw['prompt'].strip())<=200:
        raise ValueError('Prompt must contain 1–200 characters')
    if raw.get('pack') not in CATEGORIES or raw.get('themeId',raw['pack']) not in CATEGORIES:
        raise ValueError('Choose a valid category and theme')
    if type(raw.get('creationNumber')) is not int or raw['creationNumber']<1: raise ValueError('Missing creation number')
    ans=raw.get('answers')
    if not isinstance(ans,list) or (publish and len(ans)<21): raise ValueError('Prod needs at least 21 answers')
    seen=set(); answer_ids=set()
    for a in ans:
        if not isinstance(a,dict) or not isinstance(a.get('text'),str) or not a['text'].strip(): raise ValueError('Every answer needs text')
        key=a['text'].strip().casefold()
        if key in seen: raise ValueError(f'Duplicate answer: {a["text"]}')
        seen.add(key)
        if 'id' in a:
            if not isinstance(a['id'],str) or not a['id'] or a['id'] in answer_ids: raise ValueError('Answer IDs must be unique nonempty strings')
            answer_ids.add(a['id'])
        if 'score' in a and (not isinstance(a['score'],(int,float)) or not math.isfinite(a['score'])): raise ValueError('Answer scores must be finite numbers')
        if a.get('tier') not in TIERS: raise ValueError(f'Invalid rarity: {a["text"]}')
        if not isinstance(a.get('aliases',[]),list) or any(not isinstance(x,str) for x in a.get('aliases',[])):
            raise ValueError('Aliases must be an array of strings')

def compile_question(raw,old,revision_dir,writes):
    q={k:copy.deepcopy(v) for k,v in raw.items() if k!='answers' and k not in COMPILED}
    q.setdefault('historyKey',q['id']);q.setdefault('themeNumber',1);q.setdefault('themeId',q['pack'])
    answers=sorted(raw['answers'],key=lambda a:TIERS.index(a['tier']))
    rows=[];tiers={};special={};clever=[];counts={t:0 for t in TIERS};claims={}
    answer_ids={a['id'] for a in answers if a.get('id')}
    for i,a in enumerate(answers):
        if not a.get('id'):
            suffix=i; candidate=f'{q["id"]}-admin-{suffix}'
            while candidate in answer_ids:
                suffix+=1; candidate=f'{q["id"]}-admin-{suffix}'
            a['id']=candidate; answer_ids.add(candidate)
        rows.append([a.get('id') or f'{q["id"]}-{i}',a['text'],a.get('aliases',[]),a.get('source',raw.get('source','https://www.wikidata.org/')),a.get('score',len(answers)-i)])
        tiers[str(i)]=a['tier'];counts[a['tier']]+=1
        if a['tier']=='krillion': special[str(i)]=a.get('note') or f'Rare gem: {a["text"]}.'
        if a['tier']=='tooclever': clever.append(i)
        for alias in a.get('aliases',[]):
            import unicodedata
            k=unicodedata.normalize('NFD',alias.lower());k=''.join(c for c in k if not unicodedata.combining(c))
            k=re.sub(r"['’`]",'',k);k=re.sub(r'[^a-z0-9\s]',' ',k);k=re.sub(r'\b(the|a|an)\b',' ',k);k=' '.join(k.split())
            if k: claims.setdefault(k,set()).add(i)
    ds=old.get('dataset') if old else 'admin-'+q['id'][:80]
    ds_path=old and old.get('datasetPath') or f'entities/{ds}.json.bin'
    def packed(path,obj):
        data=gzip.compress(encode(obj),compresslevel=9,mtime=0);writes[revision_dir/path]=data
        return {'path':path,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    ds_ref=packed(ds_path,rows);ds_ref['count']=len(rows)
    shard=packed(f'questions/{q["id"]}.json.bin',{'members':list(range(len(rows))),'tiers':tiers,'krillion':special,'tooclever':clever,'omitAliases':sorted(k for k,v in claims.items() if len(v)>1),'aliasOwners':{k:next(iter(v)) for k,v in claims.items() if len(v)==1}})
    q.update(dataset=ds,shard=shard,answerCount=len(rows),minimumAnswers=21,tierCounts=counts)
    return q,ds_ref

def plan(root,request):
    if request.get('schema')!=1: raise ValueError('Unsupported edit request')
    ptr=read(root/'latest.json');old_dir=root/Path(ptr['manifest']).parent;manifest=read(root/ptr['manifest'])
    if request.get('baseRevision')!=ptr['revision']: raise ValueError('Prod changed while you were editing. Refresh and reopen the question.')
    changes=request.get('changes')
    if not isinstance(changes,list) or not changes: raise ValueError('No edits to apply')
    current={q['id']:q for q in manifest['questions']+manifest['archiveQuestions']};live=copy.deepcopy(current)
    schedule=read(root/'source/schedule.json');new=copy.deepcopy(manifest);writes={};deletes=set();touched=set()
    rev=ptr['revision']+1;new_dir=root/'revisions'/f'bank-{rev}'
    if new_dir.exists(): raise ValueError('Revision already exists')
    # Copy unchanged compressed payloads exactly. Only edited payloads are replaced below.
    for ref in list(manifest['datasets'].values())+[q['shard'] for q in current.values()]:
        path=ref['path']
        if not re.fullmatch(r'(entities|questions)/[a-z0-9-]+\.json\.bin',path):raise ValueError('Invalid payload path')
        writes[new_dir/path]=(old_dir/path).read_bytes()
    def normalize_raw_question(rr, qid, live_map):
        rr=copy.deepcopy(rr)
        rr['id']=qid
        rr.setdefault('historyKey',qid)
        if type(rr.get('creationNumber')) is not int or rr['creationNumber']<1:
            used_nums=[int(q.get('creationNumber') or 0) for q in live_map.values()]
            rr['creationNumber']=max(used_nums,default=0)+1
        cat=LEGACY_CAT_MAP.get(str(rr.get('pack') or rr.get('themeId') or 'general').strip().lower(), str(rr.get('pack') or rr.get('themeId') or 'general').strip().lower())
        if cat not in CATEGORIES: cat='general'
        rr['pack']=cat; rr['themeId']=cat
        raw_ans=rr.get('answers') or []
        norm_ans=[]
        seen_t=set()
        n_ans=len(raw_ans)
        for idx_a,item_a in enumerate(raw_ans):
            obj_a={'text':item_a,'aliases':[]} if isinstance(item_a,str) else dict(item_a)
            txt=str(obj_a.get('text') or '').strip()
            if not txt: continue
            k=txt.casefold()
            if k in seen_t: continue
            seen_t.add(k)
            obj_a['text']=txt
            if not isinstance(obj_a.get('aliases'),list): obj_a['aliases']=[]
            if obj_a.get('tier') not in TIERS:
                p_cap = max(1, min(3, round(n_ans*0.05))) if n_ans<50 else max(2, min(7, round(n_ans*0.025))) if n_ans<300 else max(5, min(18, round(n_ans*0.01))) if n_ans<2000 else max(10, min(50, round(n_ans*0.003)))
                pct=(idx_a/max(1,n_ans))
                obj_a['tier']='plankton' if idx_a<p_cap else 'tooclever' if pct<0.16 else 'schooler' if pct<0.46 else 'rare' if pct<0.78 else 'deepcut' if idx_a<max(1,n_ans-3) else 'krillion'
            norm_ans.append(obj_a)
        rr['answers']=norm_ans
        return rr
    # Auto-ingest any uncompiled source/questions/*.json files into live so Today/Edit/Remake work on ALL Prod questions!
    skip_ingest={c.get('id') for c in changes if c.get('kind') in ('remake','return')}
    src_q_dir=root/'source/questions'
    if src_q_dir.exists():
        for sp in sorted(src_q_dir.glob('*.json')):
            if sp.name=='_index.json': continue
            try:
                sr=read(sp); sqid=safe_id(sr.get('id') or sp.stem)
                if sqid in live or sqid in skip_ingest: continue
                nr=normalize_raw_question(sr, sqid, live)
                if len(nr.get('answers',[]))>=21:
                    validate_question(nr, sqid, publish=True)
                    compiled,dsref=compile_question(nr, None, new_dir, writes)
                    live[sqid]=compiled; new['datasets'][compiled['dataset']]=dsref
                    writes[sp]=encode(nr)
            except Exception:
                pass
    devdir=root/'source/dev/questions'
    def replace_ids(value,old_id,new_id):
        if isinstance(value,list):return [new_id if x==old_id else x for x in value] if new_id else [x for x in value if x!=old_id]
        if isinstance(value,dict):return {k:replace_ids(v,old_id,new_id) for k,v in value.items()}
        return value
    def update_refs(old_id,replacement):
        for obj in (schedule,new['beta']):
            for key in ('daily','firstEndless','extraEndless','archives'):
                if key in obj:obj[key]=replace_ids(obj[key],old_id,replacement)
        if 'dailySchedule' in new:new['dailySchedule']=replace_ids(new['dailySchedule'],old_id,replacement)
    for c in changes:
        kind=c.get('kind')
        qid=safe_id(c.get('id'))
        if qid in touched: raise ValueError('Multiple edits for the same question')
        touched.add(qid);src=root/'source/questions'/f'{qid}.json'
        if kind=='today':
            is_today=bool(c.get('isToday'))
            for obj in (schedule,new['beta']):
                daily=list(obj.get('daily') or [])
                if is_today:
                    if qid in live and qid not in daily: daily.append(qid)
                else:
                    daily=[x for x in daily if x!=qid]
                    if qid in live and qid not in (obj.get('firstEndless') or []):
                        ex=list(obj.get('extraEndless') or [])
                        if qid not in ex: ex.append(qid)
                        obj['extraEndless']=ex
                obj['daily']=daily
            continue
        if kind=='edit' and git_sha(src)!=c.get('baseSourceSha'):
            raise ValueError(f'Source changed: {qid}. Reopen it before saving.')
        original=load_full(root,qid,manifest,old_dir);raw=copy.deepcopy(c.get('question',original))
        if kind=='edit':
            validate_question(raw,qid,original,publish=True)
            compiled,dsref=compile_question(raw,current.get(qid),new_dir,writes);live[qid]=compiled;new['datasets'][compiled['dataset']]=dsref
            writes[src]=encode(raw)
        elif kind=='return':
            dest=devdir/f'{qid}.json'
            writes[dest]=encode(raw);deletes.add(src);live.pop(qid,None)
            replacement=c.get('replacementId') or None
            if replacement:
                safe_id(replacement)
                if replacement in current or replacement in touched: raise ValueError('Replacement is already in Prod or this batch')
                candidates=[p for p in devdir.glob('*.json') if p.name!='_index.json' and (p.stem==replacement or read(p).get('id',p.stem)==replacement)]
                if len(candidates)!=1: raise ValueError('Replacement is no longer in Dev')
                rp=candidates[0];rr=read(rp)
                rr['id']=replacement
                rr.setdefault('historyKey',replacement)
                if type(rr.get('creationNumber')) is not int or rr['creationNumber']<1:
                    used_nums=[int(q.get('creationNumber') or 0) for q in live.values()]
                    rr['creationNumber']=max(used_nums,default=0)+1
                cat=LEGACY_CAT_MAP.get(str(rr.get('pack') or rr.get('themeId') or 'general').strip().lower(), str(rr.get('pack') or rr.get('themeId') or 'general').strip().lower())
                if cat not in CATEGORIES: cat='general'
                rr['pack']=cat; rr['themeId']=cat
                raw_ans=rr.get('answers') or []
                norm_ans=[]
                n_ans=len(raw_ans)
                for idx_a,item_a in enumerate(raw_ans):
                    obj_a={'text':item_a,'aliases':[]} if isinstance(item_a,str) else dict(item_a)
                    if obj_a.get('tier') not in TIERS:
                        p_cap = max(1, min(3, round(n_ans*0.05))) if n_ans<50 else max(2, min(7, round(n_ans*0.025))) if n_ans<300 else max(5, min(18, round(n_ans*0.01))) if n_ans<2000 else max(10, min(50, round(n_ans*0.003)))
                        pct=(idx_a/max(1,n_ans))
                        obj_a['tier']='plankton' if idx_a<p_cap else 'tooclever' if pct<0.16 else 'schooler' if pct<0.46 else 'rare' if pct<0.78 else 'deepcut' if idx_a<max(1,n_ans-3) else 'krillion'
                    norm_ans.append(obj_a)
                rr['answers']=norm_ans
                validate_question(rr,replacement,publish=True)
                compiled,dsref=compile_question(rr,None,new_dir,writes);live[replacement]=compiled;new['datasets'][compiled['dataset']]=dsref
                writes[root/'source/questions'/f'{replacement}.json']=encode(rr);deletes.add(rp);touched.add(replacement)
            update_refs(qid,replacement)
        elif kind=='remake':
            staging_dir=root/'staging/hourly-vetting'
            cat=LEGACY_CAT_MAP.get(str(raw.get('pack') or raw.get('themeId') or 'general').strip().lower(), str(raw.get('pack') or raw.get('themeId') or 'general').strip().lower())
            if cat not in CATEGORIES: cat='general'
            stub={
                'id':qid,
                'prompt':raw.get('prompt',qid),
                'pack':cat,
                'themeId':cat,
                'flare':'',
                'remade':True,
                'doubleChecked':False,
                'limitedScopeAtLimit':False,
                'answers':[],
            }
            writes[staging_dir/f'{qid}.json']=encode(stub)+b'\n'
            deletes.add(src);live.pop(qid,None)
            update_refs(qid,None)
        else: raise ValueError('Unknown edit action')
    # Keep only live IDs in schedule & manifest dives (0 daily questions is allowed — app reports error cleanly!)
    for obj in (schedule,new['beta']):
        for key in ('daily','firstEndless','extraEndless'):
            if isinstance(obj.get(key),list):
                seen_k=set(); cleaned=[]
                for x in obj[key]:
                    if x in live and x not in seen_k: seen_k.add(x); cleaned.append(x)
                obj[key]=cleaned
        if isinstance(obj.get('archives'),dict):
            obj['archives']={ak:[x for x in av if x in live] for ak,av in obj['archives'].items()}
    archived={q['id'] for q in manifest['archiveQuestions']};archive_ids=[]
    for q in manifest['archiveQuestions']:
        if q['id'] in live:archive_ids.append(q['id'])
        else:
            c=next((c for c in changes if c['id']==q['id']),{})
            if c.get('replacementId') and c['replacementId'] in live:archive_ids.append(c['replacementId'])
    new['archiveQuestions']=[live[q] for q in archive_ids]
    new['questions']=[q for qid,q in live.items() if qid not in set(archive_ids)]
    # Category edits must not create duplicate per-theme numbers.
    used=set();numbers=set();histories=set()
    for q in new['questions']+new['archiveQuestions']:
        if q['creationNumber'] in numbers or q.get('historyKey',q['id']) in histories:raise ValueError('Question identity collides with another Prod question')
        numbers.add(q['creationNumber']);histories.add(q.get('historyKey',q['id']))
        num=int(q.get('themeNumber',1))
        while (q['themeId'],num) in used:num+=1
        q['themeNumber']=num;used.add((q['themeId'],num))
    new['revision']=rev;new['totalCount']=len(new['questions'])
    new.setdefault('approvedRelease',{}).update(activeRevision=rev,approvedCount=len(live),expectedCount=len(live))
    new.setdefault('sourceMetadata',{})['adminEditedAt']=datetime.now(timezone.utc).isoformat()
    mbytes=encode(new);writes[new_dir/'manifest.json']=mbytes
    writes[root/'latest.json']=encode({'schema':1,'revision':rev,'manifest':f'revisions/bank-{rev}/manifest.json','sha256':hashlib.sha256(mbytes).hexdigest(),'bytes':len(mbytes)})+b'\n'
    writes[root/'source/schedule.json']=encode(schedule)+b'\n'
    old_index=read(devdir/'_index.json') if (devdir/'_index.json').exists() else []
    indexed={x['file']:x for x in old_index};devpaths=(set(devdir.glob('*.json'))|{p for p in writes if p.parent==devdir})-deletes
    index=[]
    for p in sorted(devpaths):
        if p.name=='_index.json':continue
        d=json.loads(writes[p]) if p in writes else read(p)
        item={**indexed.get(p.name,{}),'file':p.name,'id':d.get('id',p.stem),'prompt':d['prompt'],'pack':d.get('pack',d.get('themeId')),'totalDistinct':len(d.get('answers',[]))}
        for key in ('flare','doubleChecked','limitedScopeAtLimit'):
            if key in d:item[key]=d[key]
        index.append(item)
    writes[devdir/'_index.json']=encode(sorted(index,key=lambda x:x['totalDistinct'],reverse=True))+b'\n'
    staging_dir=root/'staging/hourly-vetting'
    if any(p.parent==staging_dir for p in writes):
        old_sidx=read(staging_dir/'_index.json') if (staging_dir/'_index.json').exists() else []
        smap={x['file']:x for x in old_sidx if isinstance(x,dict) and x.get('file')}
        for p,b in writes.items():
            if p.parent==staging_dir and p.name!='_index.json':
                d=json.loads(b)
                smap[p.name]={'file':p.name,'id':d.get('id',p.stem),'prompt':d.get('prompt',p.stem),'pack':d.get('pack','general'),'totalDistinct':len(d.get('answers',[])),'flare':d.get('flare',''),'remade':bool(d.get('remade')),'doubleChecked':False,'limitedScopeAtLimit':False}
        writes[staging_dir/'_index.json']=encode(sorted(smap.values(),key=lambda x:(x.get('totalDistinct',0),x.get('file',''))))+b'\n'
    return writes,deletes,rev

def process(root,request_path):
    status=root/'status/prod_edits'/request_path.name
    if status.exists():return
    try:
        writes,deletes,rev=plan(root,read(request_path))
        backups={p:p.read_bytes() if p.exists() else None for p in set(writes)|deletes}
        try:
            for p,b in writes.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
            for p in deletes:
                if p.exists():p.unlink()
        except Exception:
            for p,b in backups.items():
                if b is None:
                    if p.exists():p.unlink()
                else:p.write_bytes(b)
            raise
        result={'state':'published','revision':rev,'message':f'Published revision {rev}'}
    except Exception as error:
        result={'state':'failed','message':str(error)}
    status.parent.mkdir(parents=True,exist_ok=True);status.write_bytes(encode(result)+b'\n')
    print(request_path.name,result['state'],result['message'])

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    for request_path in sorted((root/'source/admin_requests').glob('*.json')):process(root,request_path)
