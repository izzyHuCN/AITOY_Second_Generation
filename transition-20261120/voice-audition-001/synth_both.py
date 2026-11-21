
import sys, wave, numpy as np, pathlib
root=pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0,str(root/"english"/"vendor"/"sanoTTS-18e26b2b365bff41d211e516b0760021451438f1"/"pypkg"))
import sanotts
out=root/"transition-20261120"/"voice-audition-001"
texts=["Hello! I am ready to chat.","Once upon a time, a little lantern lit up the winter night.","Let's play a story. Say: play Hotel California."]
for voice in ["e12nano","heartnano"]:
    s=sanotts.Synthesizer(voice=voice,voice_dir=str(out/"packs"/voice),nano_g2p="lexicon")
    for i,t in enumerate(texts):
        res=s.synthesize(t); a=np.asarray(res.audio,dtype=np.float32)
        peak=float(np.max(np.abs(a))) or 1.0
        a16=(a/peak*0.89*32767).astype(np.int16)
        p=out/f"{voice}_{i+1}.wav"
        with wave.open(str(p),"wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(res.sample_rate); w.writeframes(a16.tobytes())
        print(p.name,round(len(a)/res.sample_rate,3),"s rms",round(float(np.sqrt(np.mean(a*a))),4))
