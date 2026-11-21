"""Bounded input metrics and explicitly opt-in, local ASR sample capture."""
from pathlib import Path
import hashlib,json,math,wave
import numpy as np

def summarize_pcm(pcm):
    values=np.asarray(pcm)
    if values.dtype!=np.int16 or values.ndim!=1 or not 0<len(values)<=128000:raise ValueError('Expected bounded mono s16 ASR input')
    squares=0.0;peak=rails=zeros=0
    for start in range(0,len(values),4096):
        chunk=values[start:start+4096].astype(np.float64)
        squares+=float(np.dot(chunk,chunk));peak=max(peak,int(np.max(np.abs(chunk))))
        rails+=int(np.count_nonzero((chunk==-32768)|(chunk==32767)));zeros+=int(np.count_nonzero(chunk==0))
    rms=math.sqrt(squares/len(values))
    return {'samples':len(values),'duration_s':len(values)/16000,'peak_abs_s16':peak,'rms_s16':rms,'rms_dBFS':20*math.log10(rms/32768) if rms else None,'digital_rail_samples':rails,'zero_fraction':zeros/len(values)}

class LocalASRSamples:
    def __init__(self,directory=None):
        self.directory=Path(directory).resolve() if directory is not None else None;self.counter=0
        if self.directory is not None:
            allowed=(Path(__file__).resolve().parent/'output/asr-captures').resolve()
            if not self.directory.is_relative_to(allowed) or self.directory==allowed or self.directory.exists():raise ValueError('ASR diagnostic samples require a new session directory under english/output/asr-captures')
    def save(self,pcm,transcript,generation,stats):
        if self.directory is None:return None
        summary=summarize_pcm(pcm);self.directory.mkdir(parents=True,exist_ok=True);self.counter+=1
        stem=f'utterance_{self.counter:04d}_generation_{generation}';audio=self.directory/(stem+'.wav');metadata=self.directory/(stem+'.json')
        if audio.exists() or metadata.exists():raise RuntimeError('ASR diagnostic output already exists')
        with wave.open(str(audio),'wb') as target:
            target.setparams((1,2,16000,0,'NONE','not compressed'));target.writeframes(np.asarray(pcm,dtype='<i2').tobytes())
        payload={'raw_greedy_transcript':transcript,'generation':generation,'input_metrics':summary,'ASR_stats':stats,'PCM_sha256':hashlib.sha256(np.asarray(pcm,dtype='<i2').tobytes()).hexdigest(),'audio_file':audio.name,'recording_opt_in':True,'local_only':True,'correct_reference_transcript_supplied':False,'human_ASR_accuracy_accepted':False}
        metadata.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        return str(audio)
