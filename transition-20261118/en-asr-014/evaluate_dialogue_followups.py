"""Measure topic-aware follow-up recovery under independent synthetic inputs."""
from evaluate_media_confirmation import (
    BASE, ROOT, RESEARCH, CARD, MODEL, C, np, synthesize, normalize,
    sequence_score, HolidayDialogue, TrieScorer, write, json,
)

TOPICS = {
    'Santa': ('Who is Santa?', {
        'where does he live': 'christmas.santa.2',
        'is he real': 'christmas.santa.3',
        'tell me more': 'christmas.santa.2',
    }),
    'pumpkins': ('Tell me about Halloween pumpkins', {
        'how can i decorate it': 'halloween.pumpkin.2',
        'does it have to be scary': 'halloween.pumpkin.4',
        'tell me more': 'halloween.pumpkin.2',
    }),
}


def main():
    out = BASE / 'followup-experiment-001'
    out.mkdir(exist_ok=False)
    cases = {}
    for name, (_, choices) in TOPICS.items():
        cases[name+'_requests'] = [(text+'.', expected) for text, expected in choices.items()]
        cases[name+'_negative'] = [(text, None) for text in (
            'Where do you live?', 'Is it really cold?', 'Tell me about space.',
            'How can I decorate a cake?', 'Does my brother have to go?',
            'Where does she live?', 'Is he a real teacher?', 'Tell me about the moon.',
            'I said it does not have to be scary.', 'Can you stop talking?',
        )]
    inputs = list(synthesize(cases))
    dll = C.CDLL(str(RESEARCH/'asr_lattice_probe.dll'))
    dll.host_open.argtypes = [C.c_char_p]
    dll.host_asr.argtypes = [C.POINTER(C.c_int16), C.c_int, C.c_char_p, C.c_int, C.POINTER(C.c_double)]
    dll.research_lattice.argtypes = [C.POINTER(C.c_int8), C.c_int, C.POINTER(C.c_int)]
    dll.research_vocab.argtypes = [C.c_int]
    dll.research_vocab.restype = C.c_char_p
    assert dll.host_open(str(MODEL).encode()) == 0
    rows = []
    try:
        vocab = [dll.research_vocab(i).decode() for i in range(256)]
        for kind, ref, expected, pcm in inputs:
            if isinstance(pcm,str):
                rows.append({'kind':kind, 'reference':ref, 'fixture_error':pcm})
                continue
            topic = kind.split('_')[0]
            setup, choices = TOPICS[topic]
            # The scorer sees the topic established by the previous valid turn.
            scorer = TrieScorer([{'text':t,'identity':v} for t,v in choices.items()],vocab)
            d = HolidayDialogue(CARD)
            d.route(setup, now=0)
            raw = C.create_string_buffer(1024)
            stats = (C.c_double*3)()
            assert dll.host_asr(pcm.ctypes.data_as(C.POINTER(C.c_int16)), len(pcm), raw, len(raw), stats)==0
            text = raw.value.decode()
            current = d.route(text, now=1,input_mode='asr_final')
            meta = (C.c_int*4)()
            size = dll.research_lattice(None,0,meta)
            lattice = np.empty(size,np.int8)
            assert dll.research_lattice(lattice.ctypes.data_as(C.POINTER(C.c_int8)),size,meta)==size
            lp = lattice.reshape(meta[0],257).astype(np.float64)*2.0**meta[2]
            lp -= lp.max(axis=1,keepdims=True)
            lp -= np.log(np.exp(lp).sum(axis=1,keepdims=True))
            scores=scorer.score(lp)
            order=np.argsort(scores)[::-1]
            best,second=order[:2]
            proposal=scorer.rows[best]
            prior=None
            sequence=[]
            for token in np.argmax(lp,axis=1):
                if token!=prior and token!=256:
                    sequence.append(token)
                prior=token
            cost = float((scores[best]-sequence_score(lp,sequence,256))/len(lp))
            gap = float(scores[best]-scores[second])
            raw_first = normalize(text).split()[:1]
            target_first = proposal['text'].split()[:1]
            # A different question word signals a different request. Compare
            # also with the unrestricted observed transcript.
            suggest = (current.get('decision') in ('fallback.unclear','fallback.knowledge')
                       and raw_first==target_first and cost>=-0.85 and gap>=8)
            rows.append({'kind':kind,'reference':ref,'raw':text,'expected':expected,
                         'current':current.get('decision'),'top':proposal,
                         'candidate_vs_greedy_per_frame':cost,'margin':gap,
                         'suggested':proposal['identity'] if suggest else None})
    finally:
        dll.host_close()
    valid=[r for r in rows if 'fixture_error' not in r]
    positives=[r for r in valid if r['expected']]
    negatives=[r for r in valid if not r['expected']]
    summary={'synthetic_positive_count':len(positives),'synthetic_negative_count':len(negatives),
             'fixture_errors':len(rows)-len(valid),
             'baseline_correct_followups':sum(r['current']==r['expected'] for r in positives),
             'extra_correct_confirmations':sum(r['suggested']==r['expected'] for r in positives),
             'wrong_confirmations':sum(r['suggested'] is not None and r['suggested']!=r['expected'] for r in valid),
             'negatives_with_wrong_closed_set_top':len(negatives),
             'production_changed':False,'human_dialogue_holdout':False}
    write(out/'RESULT.json',{'summary':summary,'results':rows})
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    main()
