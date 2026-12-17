"""Shared snapshot feature extraction and native-Git replay. No repository code runs."""
import sys, os, json, subprocess, hashlib, math
from pathlib import Path
from functools import lru_cache
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent / 'vendor'))
import pygit2
VERSION = '1.0.0'
FEATURES = ['files_a','files_b','shared_files','file_jaccard','overlap_hunk_pairs','line_overlap_files',
 'net_added_a','net_deleted_a','net_added_b','net_deleted_b','shared_net_churn',
 'commits_a','commits_b','authors_a','authors_b','shared_authors','author_jaccard',
 'commit_churn_a','commit_churn_b','shared_commit_touches','file_type_count',
 'binary_files','divergence_hours','last_commit_gap_hours','snapshot_conflict']

def dump(path, value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8');tmp.replace(path)

def env_for(repo, scratch=None):
    e=dict(os.environ,GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',GIT_ATTR_NOSYSTEM='1')
    if scratch:
        Path(scratch).mkdir(parents=True,exist_ok=True)
        e.update(GIT_OBJECT_DIRECTORY=str(scratch),GIT_ALTERNATE_OBJECT_DIRECTORIES=str(Path(repo)/'objects'))
    return e

def run_git(repo,args,data=None,scratch=None,timeout=300):
    return subprocess.run(['git','-c','core.hooksPath='+str(ROOT/'empty-hooks'),
        '-c','core.attributesFile='+os.devnull,'-c','merge.renames=true','-c','merge.renameLimit=1000',
        '-c','merge.directoryRenames=conflict','-C',str(repo),*args],input=data,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env_for(repo,scratch),timeout=timeout)

def replay(repo,pairs,scratch):
    """Native batch status 1=clean, 0=conflict (opposite of single-command exit codes)."""
    if not pairs:return []
    try:
        p=run_git(repo,['merge-tree','--write-tree','--stdin','--no-messages','--name-only'],
            ''.join(a+' '+b+'\n' for a,b in pairs).encode(),scratch)
        if p.returncode!=0:raise RuntimeError(p.stderr.decode('utf-8','replace')[:1000])
        blocks=p.stdout.split(b'\0\0')
        if blocks[-1]!=b'':raise RuntimeError('incomplete batch framing')
        blocks=blocks[:-1]
        if len(blocks)!=len(pairs):raise RuntimeError('batch result count mismatch')
        result=[]
        for block in blocks:
            fields=block.split(b'\0')
            if fields[0] not in (b'0',b'1') or len(fields[1])!=40:raise RuntimeError('invalid replay record')
            result.append(dict(label=int(fields[0]==b'0'),batch_status=int(fields[0]),tree=fields[1].decode(),
                conflicted_paths=[x.decode('utf-8','surrogateescape') for x in fields[2:] if x],
                status='ok',stderr=p.stderr.decode('utf-8','replace')[:2000]))
        return result
    except Exception as exc:
        if len(pairs)>1:
            mid=len(pairs)//2
            return replay(repo,pairs[:mid],scratch)+replay(repo,pairs[mid:],scratch)
        return [dict(label=None,status='unknown',error=str(exc))]

def ranges_overlap(a,b):
    x,n=a;y,m=b
    if n==0 and m==0:return x==y
    if n==0:return y-1<=x<=y+m-1
    if m==0:return x-1<=y<=x+n-1
    return max(x,y)<min(x+n,y+m)

class Extractor:
    def __init__(self,path,graph=None,max_commits=2000):
        self.path=Path(path);self.repo=pygit2.Repository(str(path));self.max_commits=max_commits
        self.graph=graph or {};self.max_times={}
        self.changes=lru_cache(maxsize=256)(self.changes)
        self.base=lru_cache(maxsize=20000)(self.base)
        self._side_commits=lru_cache(maxsize=128)(self._side_commits)
        self._summary=lru_cache(maxsize=50000)(self._summary_uncached)
    def node(self,sha):
        if sha not in self.graph:
            c=self.repo[sha];self.graph[sha]=dict(parents=[str(x) for x in c.parent_ids],committed_at_epoch=c.commit_time)
        return self.graph[sha]
    def max_time(self,sha):
        stack=[(sha,False)]
        while stack:
            s,expanded=stack.pop()
            if s in self.max_times:continue
            n=self.node(s)
            if expanded:self.max_times[s]=max([n['committed_at_epoch']]+[self.max_times[p] for p in n['parents']])
            else:
                stack.append((s,True));stack.extend((p,False) for p in n['parents'] if p not in self.max_times)
        return self.max_times[sha]
    def at_time(self,tip,cutoff):
        s=tip
        while self.max_time(s)>cutoff:
            parents=self.node(s)['parents']
            if not parents:raise ValueError('no_ancestor_at_cutoff')
            s=parents[0]
        return s
    def base(self,a,b):
        oid=self.repo.merge_base(pygit2.Oid(hex=a),pygit2.Oid(hex=b))
        if oid is None:raise ValueError('unrelated_histories')
        return str(oid)
    def changes(self,a,b):
        # Renames deliberately represented as delete/add; paths stay in base coordinates.
        d=self.repo.diff(self.repo[a].tree,self.repo[b].tree,context_lines=0,interhunk_lines=0,
            flags=pygit2.enums.DiffOption.INCLUDE_TYPECHANGE)
        out={}
        for patch in d:
            delta=patch.delta; path=delta.old_file.path or delta.new_file.path
            _,added,deleted=patch.line_stats
            out[path]=dict(added=added,deleted=deleted,binary=int(delta.is_binary),
                ranges=[(h.old_start,h.old_lines) for h in patch.hunks])
        return out
    def _summary_uncached(self,sha):
        c=self.repo[sha]
        if not c.parents:return 0,frozenset()
        d=self.repo.diff(c.parents[0].tree,c.tree,context_lines=0,interhunk_lines=0,flags=pygit2.enums.DiffOption.INCLUDE_TYPECHANGE)
        stats=d.stats
        return stats.insertions+stats.deletions,frozenset(delta.old_file.path or delta.new_file.path for delta in d.deltas)
    def _side_commits(self,tip,base,cutoff):
        walker=self.repo.walk(pygit2.Oid(hex=tip),pygit2.GIT_SORT_TOPOLOGICAL)
        walker.hide(pygit2.Oid(hex=base))
        commits=[]
        for c in walker:
            commits.append(c)
            if len(commits)>self.max_commits:raise ValueError('branch_exceeds_2000_commits')
            if c.commit_time>cutoff:raise ValueError('future_commit_in_snapshot')
        return commits
    def side(self,tip,base,cutoff,shared):
        commits=self._side_commits(tip,base,cutoff)
        authors=set();churn=0;touches=0
        for c in commits:
            authors.add((c.author.email or c.author.name or '').strip().lower())
            value,paths=self._summary(str(c.id));churn+=value;touches+=len(paths&shared)
        return len(commits),authors,churn,touches
    def extract(self,a,b,cutoff):
        if self.max_time(a)>cutoff or self.max_time(b)>cutoff:raise ValueError('future_ancestry')
        base=self.base(a,b)
        if base in (a,b):raise ValueError('no_two_sided_divergence')
        self._side_commits(a,base,cutoff);self._side_commits(b,base,cutoff)
        da=self.changes(base,a);db=self.changes(base,b)
        shared=set(da)&set(db);union=set(da)|set(db)
        pairs=0;overlap_files=0
        for path in shared:
            n=sum(ranges_overlap(x,y) for x in da[path]['ranges'] for y in db[path]['ranges'])
            pairs+=n;overlap_files+=int(n>0)
        ca,aa,cha,ta=self.side(a,base,cutoff,shared)
        cb,ab,chb,tb=self.side(b,base,cutoff,shared)
        f=dict(files_a=len(da),files_b=len(db),shared_files=len(shared),file_jaccard=len(shared)/max(1,len(union)),
            overlap_hunk_pairs=pairs,line_overlap_files=overlap_files,
            net_added_a=sum(x['added'] for x in da.values()),net_deleted_a=sum(x['deleted'] for x in da.values()),
            net_added_b=sum(x['added'] for x in db.values()),net_deleted_b=sum(x['deleted'] for x in db.values()),
            shared_net_churn=sum(da[p]['added']+da[p]['deleted']+db[p]['added']+db[p]['deleted'] for p in shared),
            commits_a=ca,commits_b=cb,authors_a=len(aa),authors_b=len(ab),shared_authors=len(aa&ab),
            author_jaccard=len(aa&ab)/max(1,len(aa|ab)),commit_churn_a=cha,commit_churn_b=chb,
            shared_commit_touches=ta+tb,file_type_count=len({Path(p).suffix.lower() or '<none>' for p in union}),
            binary_files=sum(x['binary'] for x in list(da.values())+list(db.values())),
            divergence_hours=(cutoff-self.node(base)['committed_at_epoch'])/3600,
            last_commit_gap_hours=abs(self.node(a)['committed_at_epoch']-self.node(b)['committed_at_epoch'])/3600)
        return f,dict(snapshot_base=base,shared_paths=sorted(shared),snapshot_a=a,snapshot_b=b,snapshot_at=cutoff,
            file_overlap_baseline=int(bool(shared)),line_overlap_baseline=int(overlap_files>0 or any(da[p]['binary'] or db[p]['binary'] for p in shared)))
    def snapshot(self,case,fraction):
        a,b=case['parents'];base=self.base(a,b)
        if base in (a,b):raise ValueError('final_no_two_sided_divergence')
        start=self.node(base)['committed_at_epoch'];end=self.node(b)['committed_at_epoch']
        merge_time=case['committed_at_epoch']
        if end<=start or max(self.max_time(a),self.max_time(b))>merge_time:raise ValueError('invalid_timestamps')
        cutoff=int(start+fraction*(end-start))
        if cutoff>=merge_time:raise ValueError('cutoff_not_early')
        sa=self.at_time(a,cutoff);sb=self.at_time(b,cutoff)
        if sb==b:raise ValueError('source_not_early')
        f,meta=self.extract(sa,sb,cutoff)
        meta.update(snapshot_fraction=fraction,final_base=base,merge_at=merge_time,
            lead_time_hours=(merge_time-cutoff)/3600,source_final=b,target_final=a)
        return f,meta
