"""Flag cross-edition title collisions for review, without merging on a score."""
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import combinations
from curate import BASE, OLD, ROOT, key, load, write


def main():
    old = load(OLD/'STORIES_939.json')['entries']
    active = load(ROOT/'production_library/user-test-011/common/catalog.json')['stories']
    entries = {}
    for row in active:
        entries[row['story_id']] = (row['title'], 'active', [row['title'], row.get('printed_title',''), *row['aliases']])
    for row in old:
        entries[row['id']] = (row['title'], row['source_key'], [row['title'],row['original_title']])
    index = defaultdict(set)
    normalized = {}
    for ident, (_, _, variants) in entries.items():
        normalized[ident] = {key(t) for t in variants if t and key(t)}
        for title in normalized[ident]:
            for word in set(title.split()):
                if len(word) >= 4:
                    index[word].add(ident)
    candidates = set()
    for ids in index.values():
        if len(ids) <= 45:
            candidates.update(combinations(sorted(ids),2))
    rows=[]
    for left,right in sorted(candidates):
        title_l, source_l, _ = entries[left]
        title_r, source_r, _ = entries[right]
        if source_l == source_r:
            continue
        best=0
        for a in normalized[left]:
            for b in normalized[right]:
                if min(len(a),len(b))<9 or min(len(a),len(b))/max(len(a),len(b))<.68:
                    continue
                best=max(best, SequenceMatcher(None,a,b,autojunk=False).ratio())
        if best >= .86:
            rows.append({'left':left,'left_title':title_l,'left_source':source_l,'right':right,
                         'right_title':title_r,'right_source':source_r,'title_similarity':round(best,3),
                         'review':'compare narrative before assigning a unique work ID'})
    rows.sort(key=lambda r:-r['title_similarity'])
    out=BASE/'review-001/TITLE_COLLISION_QUEUE.json'
    if out.exists():
        raise SystemExit('Previous report already exists')
    write(out,{'baseline':len(active),'prior_candidates':len(old),'near_title_pairs':len(rows),'pairs':rows})
    print(len(rows))


if __name__ == '__main__':
    main()
