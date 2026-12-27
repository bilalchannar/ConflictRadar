"""Frozen lab table -> the published data file (plain arrays, no pickles). python convert.py <in.npz> <out.npz>"""
import sys,numpy as np
d=np.load(sys.argv[1],allow_pickle=True)
s=lambda k:np.array([str(x) for x in d[k]])
o=dict(X=d['X'].astype(np.float32),Z=d['Z'].astype(np.float32),y=d['y'].astype(np.int8),snapshot_fraction=d['fr'].astype(np.float32),kind=(d['src']==2).astype(np.int8),repository=s('r'),owner=s('g'),
 asked_at=d['t'].astype(np.int64),finished_at=d['done'].astype(np.int64),key=s('key'),feature_names=s('names'),context_feature_names=s('znames'))
for k in('X','Z'):
    a,b=d[k].astype(float),o[k].astype(float);print(k,d[k].dtype,'largest relative rounding',np.nanmax(np.abs(a-b)/(1+np.abs(a))),'same NaN',(np.isnan(a)==np.isnan(b)).all())
print(o['asked_at'][:3],d['t'][:3],'finished before asked:',(o['finished_at']<o['asked_at']).sum(),{k:v.shape for k,v in o.items()},np.unique(o['snapshot_fraction']))
np.savez_compressed(sys.argv[2],**o)
