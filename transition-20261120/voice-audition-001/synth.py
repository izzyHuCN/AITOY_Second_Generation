
import sys, wave, numpy as np, pathlib, json
root=pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(root/"english"/"vendor"/"sanoTTS-18e26b2b365bff41d211e516b0760021451438f1"/"pypkg"))
import sanotts
pack=root/"transition-20261120"/"voice-audition-001"/"packs"/"heartnano"
s=sanotts.Synthesizer(voice="heartnano",voice_dir=str(pack),nano_g2p="lexicon")
texts=["Hello! I am ready to chat.","Once upon a time, a little lantern lit up the winter night.","Let's play a story. Say: play Hotel California."]
out=root/"transition-20261120"/"voice-audition-001"
for i,t in enumerate(texts):
    res=s.synthesize(t)
    a=np.asarray(res.audio,dtype=np.float32)
    peak=float(np.max(np.abs(a))) or 1.0
    a16=(a/peak*0.89*32767).astype(np.int16)
    p=out/f"heartnano_{i+1}.wav"
    with wave.open(str(p),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(res.sample_rate); w.writeframes(a16.tobytes())
    print(p.name,res.sample_rate,len(a)/res.sample_rate,"s", "rms",float(np.sqrt(np.mean(a*a))))
