"""v4 rows (130 features, native-Git labels) for a repository that is not in the v4 tables. Same rules as mine_v4.py; past merges are replayed only when needed.
   python mine.py <project> <repos|sealed> <cap> owner/name"""
import sys,os,json,time,hashlib,pickle,collections,subprocess,shutil
from pathlib import Path
P,FOLDER,CAP=sys.argv[1],sys.argv[2],int(sys.argv[3]);sys.path.insert(0,P+'/pipeline')
import engine;from engine import Extractor,run_git,FEATURES,pygit2
from engine_v4 import RichExtractor,GitHistory,LOG_ARGS,parse_log,merge_info
ROOT=Path('D:/ConflictRadar-v5');FAST=Path('D:/ConflictRadar-v5/work/replay')
FR=[float(x) for x in os.environ.get('CR_FR','.25,.5,.75').split(',')]
class Fast(Extractor):
    def _summary_uncached(s,sha):
        c=s.index.get(sha)
        if c is None or not s.graph[sha]['parents']:return super()._summary_uncached(sha)
        return sum(u+v for _,u,v in c['files']),frozenset(p for p,_,_ in c['files'])
def main(name):
    key=name.replace('/','__');repo=Path(os.environ.get('CR_REPOS',ROOT/('repos' if FOLDER=='extra' else FOLDER)))/(key+'.git');out=ROOT/('mined_'+FOLDER)/(key+'.pkl');out.parent.mkdir(exist_ok=True)
    if out.exists():return
    t0=time.time();log=lambda *m:print(name,*m,f'{time.time()-t0:.0f}s',flush=True);sel=['--branches','--tags']+(['--glob=refs/pull/*/head'] if FOLDER=='extra' else [])
    graph={};merges=[]
    for l in run_git(repo,['log',*sel,'--format=%H %ct %P'],timeout=3000).stdout.decode().splitlines():
        h,c,*ps=l.split();graph[h]=dict(parents=ps,committed_at_epoch=int(c))
        if len(ps)==2:merges.append(h)
    if FOLDER=='extra':
        inside=set(run_git(repo,['rev-list','--branches','--tags']).stdout.decode().split());merges=[s for s in merges if s not in inside]
    commits={c['sha']:c for c in parse_log(run_git(repo,['log',*sel,'--no-merges']+LOG_ARGS,timeout=5400).stdout)}
    x=Fast(repo,graph);x.index=commits;scratch=FAST/key;h=GitHistory(repo,x,scratch);h.commit_cache=commits;rx=RichExtractor(x,h)
    seen={}
    for s in sorted(merges,key=lambda s:(graph[s]['committed_at_epoch'],s)):seen.setdefault(hashlib.sha256(' '.join(sorted(graph[s]['parents'])).encode()).hexdigest(),s)
    why=collections.Counter();snaps=[];n=0
    for k in sorted(seen):                         # hash order: which merges are used never depends on their outcome
        if n>=CAP:break
        s=seen[k];case=dict(parents=graph[s]['parents'],committed_at_epoch=graph[s]['committed_at_epoch']);got=False
        if not merge_info(x,s)['eligible']:why['not diverged']+=1;continue
        for fr in FR:
            try:f,m=x.snapshot(case,fr)
            except(ValueError,KeyError,pygit2.GitError) as e:why[str(e)[:40]]+=1;continue
            snaps.append((k,s,fr,f,m));got=True
        n+=got
    log('commits',len(graph),'merges',len(merges),'usable',n,'snapshots',len(snaps),dict(why.most_common(4)))
    HALF=os.environ.get('CR_HALF')=='1'                 # which merges are used is decided by all three snapshots; only the scored one is worked out in full
    S=sorted((i for i in range(len(snaps)) if not HALF or snaps[i][2]==.5),key=lambda i:snaps[i][4]['snapshot_at']);final=h.merge_outcomes(list(dict.fromkeys(q[1] for q in snaps)));final={r['sha']:r for r in final};rows=[];bad=collections.Counter()
    for i in range(0,len(S),100):
        part=[snaps[j] for j in S[i:i+100]]
        for(k,s,fr,f,m),r in zip(part,engine.replay(repo,[(q[4]['snapshot_a'],q[4]['snapshot_b']) for q in part],scratch)):
            if r['label'] is None or final[s]['label'] is None:bad['replay']+=1;continue
            f['snapshot_conflict']=r['label']
            try:e=rx.rich(m['snapshot_a'],m['snapshot_b'],m['snapshot_at'],f,m,r)
            except Exception as ex:bad[repr(ex)[:60]]+=1;continue
            rows.append(dict(case=k,merge=s,fr=fr,y=final[s]['label'],a=m['snapshot_a'],b=m['snapshot_b'],t=m['snapshot_at'],merged_at=m['merge_at'],base=f,rich=e,conflicted=final[s]['conflicted'][:200]))
    pickle.dump(rows,open(str(out)+'.tmp','wb'),5);os.replace(str(out)+'.tmp',out);shutil.rmtree(scratch,ignore_errors=True)
    y=[r['y'] for r in rows if r['fr']==.5];log('DONE rows',len(rows),'at 50%',len(y),*(() if FOLDER=='sealed' else ('conflicts',sum(y))),'errors',dict(bad))
main(sys.argv[4])
