"""Development candidate only. Compute both trim boundaries before a single feature pass."""
import numpy as np
def choose(peak,p20,base_frames,wide_frames):
    return bool(peak<0.06 and p20<0.005 and wide_frames*2>=base_frames*3)
def recommend(pcm, cfg, pipeline):
    """Returns chosen P7 config and diagnostic counts. Never edits the frozen config."""
    if cfg['sample_rate']!=16000 or cfg['trim']['abs_floor_rms']!=.02 or cfg['dc_removal'] or cfg['pad']['enable']:
        raise ValueError('Expected unpadded P7 trim-only config')
    rms=pipeline._rms_frames(pcm,320)
    if rms is None:return cfg,{}
    wide={**cfg,'trim':{**cfg['trim'],'abs_floor_rms':.005}}
    def frames(c):
        samples=len(pipeline.trim(pcm,c)[0])
        return (max(400,samples)//160+2)//2
    n,m=frames(cfg),frames(wide)
    peak,p20=float(rms.max()),float(np.percentile(rms,20))
    fired=choose(peak,p20,n,m)
    result={**(wide if fired else cfg)}
    result.pop('param_hash',None)
    result['param_hash']=pipeline.param_hash(result)
    return result,dict(peak=peak,p20=p20,base=n,wide=m,trigger=fired,rule='quiet-probe-020-v1')
