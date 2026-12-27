"""JSON inference interface. Serves v4 bundles, and still serves the original v3 bundle."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
import argparse,json,re,sys,hashlib
import math
from pathlib import Path
import joblib,numpy as np
from engine import ROOT,VERSION,FEATURES,Extractor,replay

def source_hash(name):
    # Line endings are normalised so a Windows checkout with CRLF is still recognised.
    return hashlib.sha256(Path(__file__).with_name(name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()

def blend(bundle,vector):
    """v4 score: mean of the boosted-tree average and the linear model."""
    trees=np.mean([m.predict_proba(vector)[:,1] for m in bundle['trees']],axis=0)
    return bundle['tree_weight']*trees+(1-bundle['tree_weight'])*bundle['linear'].predict_proba(vector)[:,1]

def calibrate(bundle,score):
    a,b=bundle['calibration'];s=np.clip(score,1e-6,1-1e-6)
    return 1/(1+np.exp(-(a*np.log(s/(1-s))+b)))

def predict(model_path,request,operating_point=None,threshold=None):
    bundle=joblib.load(model_path);v4=bundle.get('kind')=='v4'
    if v4:
        if bundle['base_feature_names']!=FEATURES:raise ValueError('Model/extractor schema mismatch')
        for name,expected in bundle['extractor_hashes'].items():
            if source_hash(name)!=expected:raise ValueError('Extractor source differs from trained model: '+name)
    else:
        if bundle['version']!=VERSION or bundle['feature_names']!=FEATURES:raise ValueError('Model/extractor schema mismatch')
        if 'extractor_sha256' in bundle and bundle['extractor_sha256']!=hashlib.sha256(Path(__file__).with_name('engine.py').read_bytes()).hexdigest():raise ValueError('Extractor source differs from trained model')
    selected=operating_point or bundle.get('default_operating_point','default')
    available=bundle.get('thresholds',{'default':bundle['threshold']})
    if selected not in available:raise ValueError('Operating point unavailable for this model: '+selected)
    model_threshold=available[selected]
    if threshold is None:
        selected_threshold=model_threshold
        threshold_source='model_default'
    else:
        if isinstance(threshold,bool) or not isinstance(threshold,(int,float)) or not math.isfinite(threshold) or not 0<=threshold<=1:
            raise ValueError('Threshold must be a finite number between 0 and 1')
        selected_threshold=float(threshold)
        threshold_source='custom'
    a,b=request['branch_a'],request['branch_b']
    if not all(re.fullmatch('[0-9a-f]{40}',s) for s in [a,b]):raise ValueError('Branch inputs must be pinned 40-character commit SHAs')
    path=Path(request['repository_path']).resolve();cutoff=int(request['observed_at'])
    scratch=ROOT/'work'/'inference-objects'
    e=Extractor(path);features,meta=e.extract(a,b,cutoff)
    result=replay(path,[(a,b)],scratch)[0]
    if result['label'] is None:raise ValueError('Snapshot replay unavailable: '+result.get('error','unknown'))
    features['snapshot_conflict']=result['label'];extra={}
    if v4:
        from engine_v4 import RichExtractor,GitHistory
        rich=RichExtractor(e,GitHistory(path,e,scratch)).rich(a,b,cutoff,features,meta,result)
        vector=np.asarray([[features[n] for n in FEATURES]+[rich[n] for n in bundle['extended_feature_names']]],dtype=float)
    else:vector=np.asarray([[features[n] for n in FEATURES]],dtype=float)
    if not np.isfinite(vector).all():raise ValueError('Nonfinite features')
    if v4:
        score=float(blend(bundle,vector)[0])
        extra=dict(calibrated_probability=float(calibrate(bundle,score)),
            extended_features={n:float(rich[n]) for n in bundle['extended_feature_names']},
            extended_feature_version=bundle['extended_feature_version'])
    else:score=float(bundle['model'].predict_proba(vector)[0,1])
    return dict(risk_score=score,threshold=selected_threshold,above_threshold=score>=selected_threshold,
        operating_point=selected,risk_score_kind='uncalibrated_model_score',
        threshold_source=threshold_source,model_version=bundle['version'],
        operating_points={name:dict(threshold=value,above_threshold=score>=value) for name,value in available.items()},
        model_status='research_candidate',features=features,shared_files=meta['shared_paths'],
        baselines=dict(same_files=meta['file_overlap_baseline'],same_lines=meta['line_overlap_baseline'],
            trial_merge=result['label']),
        snapshot_conflict=result['label'],observed_at=cutoff,feature_version=VERSION,**extra)

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--request',required=True);p.add_argument('--output');p.add_argument('--operating-point',choices=['precision','balanced']);p.add_argument('--threshold',type=float);a=p.parse_args()
    result=predict(a.model,json.loads(Path(a.request).read_text()),a.operating_point,a.threshold)
    text=json.dumps(result,indent=2,allow_nan=False)
    if a.output:Path(a.output).write_text(text+'\n',encoding='utf-8')
    print(text)
if __name__=='__main__':main()
