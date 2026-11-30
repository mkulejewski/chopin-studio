"""Compare source-bound Practice notes and Learning attack bundles without grading."""
from collections import Counter, defaultdict
from fractions import Fraction

from .comparison import aligned_bars, measures


def attacks(part, *, pitch_only=False):
    for bar in part:
        groups=defaultdict(list)
        for e in bar["events"]:
            if e["pitch"] is not None and "stop" not in e.get("ties",()):
                groups[(Fraction(e["onset"]),str(e["staff"]))].append(e)
        yield {k:sorted(v,key=lambda e:Fraction(e["pitch"])) for k,v in groups.items()}


def consolidated(path):
    parts=measures(path)
    if len(parts)==1:
        return parts[0]
    # Two separately encoded single-staff piano parts are common in the
    # existing references. Require matching bar labels and upper/lower clefs.
    if len(parts)!=2 or [b["number"] for b in parts[0]]!=[b["number"] for b in parts[1]]:
        raise ValueError("Piano part correspondence requires inspection")
    def clef(part):
        return next((v[2] for _,s in part[0]["signs"] if s[0]=="clef" for v in s[3] if v[0]=="sign"),None)
    if [clef(part) for part in parts] != ["G","F"]:
        raise ValueError("Staff correspondence requires inspection")
    return [{**bar, "events":[{**e,"staff":str(staff)} for staff,part in enumerate(parts,1)
                              for e in part[i]["events"]]} for i,bar in enumerate(parts[0])]


def learning_bars(bundle):
    result=[]
    for measure in bundle["measures"]:
        events=[]
        for staff,groups in enumerate(measure["staves"],1):
            for index,(beat,pitches) in enumerate(groups):
                spellings=measure.get("spellings",[[],[]])[staff-1]
                for n,pitch in enumerate(pitches):
                    sp=spellings[index][n] if spellings else {}
                    events.append(dict(pitch=str(pitch),onset=str(Fraction(beat)),staff=str(staff),
                                       spelling=(sp.get("step"),str(sp.get("alter",0)),str(sp.get("octave")))))
        result.append(dict(number=str(measure["number"]),events=events))
    return result


def evidence(expected, observed, *, learning=False):
    counts=Counter()
    queue=[]
    paired=0
    left_groups,right_groups=list(attacks(expected)),list(attacks(observed))
    for i,j,status in aligned_bars(expected,observed):
        if status!="paired":
            queue.append(dict(reason=status if isinstance(status,str) else "uncertain alignment",
                              reference_position=None if i is None else i+1,
                              candidate_position=None if j is None else j+1))
            continue
        paired+=1
        left,right=left_groups[i],right_groups[j]
        for key in sorted(left.keys() | right.keys()):
            a,b=left.get(key,[]),right.get(key,[])
            ap,bp=[e["pitch"] for e in a],[e["pitch"] for e in b]
            counts["exact_pitch_occurrences"]+=sum((Counter(ap)&Counter(bp)).values())
            counts["aligned_reference_notes"]+=len(a)
            counts["aligned_candidate_notes"]+=len(b)
            counts["exact_staff_attacks"]+=int(ap==bp)
            counts["aligned_staff_attack_positions"]+=1
            fields=["spelling"] if learning else ["spelling","duration","voice","grace","ties","ornaments"]
            differences=[f for f in fields if [e.get(f) for e in a]!=[e.get(f) for e in b]]
            if ap!=bp or differences:
                queue.append(dict(reference_measure=expected[i]["number"],candidate_measure=observed[j]["number"],
                                  onset=str(key[0]),staff=key[1],expected=ap,observed=bp,fields=differences))
    return {"reference_measures":len(expected),"candidate_measures":len(observed),"paired_measures":paired,
            "reference_notes":sum(len(v) for b in left_groups for v in b.values()),
            "candidate_notes":sum(len(v) for b in right_groups for v in b.values()),
            **counts,"inspection_items":len(queue),"queue":queue}
