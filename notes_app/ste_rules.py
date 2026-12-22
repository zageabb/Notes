"""Limited, inspectable STE Issue 9 review aids; not a compliance engine."""
from bisect import bisect_right
from collections import Counter
import re

from .dictionary import DictionaryError
from .ste import TOKEN, mask_markdown, normalized

PROFILES = {"procedural": 20, "descriptive": 25}
RULES_VERSION = "notes-ste-rules-1"
# Abbreviations are a conservative boundary heuristic, not a normative list.
ABBREVIATIONS = {"e.g.", "i.e.", "etc.", "fig.", "no.", "mr.", "ms.", "dr.", "vs."}
BOUNDARY = re.compile(r"[.!?]+")
LIST = re.compile(r"^\s{0,3}(?:[-+*]|\d+[.)])\s+")
HEADING = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
PASSIVE = re.compile(r"\b(?:am|is|are|was|were|be|been|being)\s+(?:[A-Za-z]+ly\s+)?(?:[A-Za-z]+ed|made|done|held|built|written|given|shown|found|put|seen|taken|set|sent)\b", re.I)


def validate_profile(profile):
    if not isinstance(profile,str) or profile not in PROFILES:
        raise DictionaryError("Select procedural or descriptive writing.")
    return profile


def prose_blocks(masked):
    """Return contiguous prose spans; treat list items as independent units.
    Headings and pipe table blocks retain lexical review but not sentence metrics.
    """
    lines = list(re.finditer(r"[^\n]*(?:\n|$)", masked))
    table_lines=set()
    for i,line in enumerate(lines):
        if i not in table_lines and TABLE_SEP.fullmatch(line.group().rstrip("\r\n")):
            if i and "|" in lines[i-1].group():
                table_lines.update((i-1,i))
                for j in range(i+1,len(lines)):
                    if "|" not in lines[j].group() or not lines[j].group().strip():
                        break
                    table_lines.add(j)
    blocks=[]; skipped=Counter(); start=end=None
    def flush():
        nonlocal start,end
        if start is not None:
            blocks.append((start,end,False))
        start=end=None
    for i,line in enumerate(lines):
        value=line.group()
        visible=value.replace("\x00"," ")
        if HEADING.match(visible) or i in table_lines:
            flush();skipped["headings" if HEADING.match(visible) else "table_lines"]+=1;continue
        if not visible.strip() or not TOKEN.search(visible):
            flush();continue
        item=LIST.match(visible)
        if item:
            flush()
            blocks.append((line.start()+item.end(),line.end(),True))
            continue
        if start is None:
            start=line.start()
        end=line.end()
    flush()
    return blocks,dict(skipped)


def sentences(masked,start,end):
    cursor=start
    for m in BOUNDARY.finditer(masked,start,end):
        stop=m.end()
        if stop<end and not (masked[stop].isspace() or masked[stop] in "\x00\"'”’) ]"):
            continue
        # Do not split common abbreviations or single-letter initialisms.
        prefix=masked[max(start,m.start()-8):stop].lower()
        if m.group()=="." and (any(re.search(r"(?<![a-z])"+re.escape(a)+r"$",prefix) for a in ABBREVIATIONS)
                or re.search(r"(?:^|[^a-z])[a-z]\.$",prefix)):
            continue
        yield cursor,stop
        cursor=stop
    if cursor<end:
        yield cursor,end


def rule_report(source,lexical,profile):
    """Use the same masking and source snapshot as lexical checking."""
    profile=validate_profile(profile)
    masked,_=mask_markdown(source)
    blocks,skipped=prose_blocks(masked)
    offsets=[0]
    for ch in source:
        offsets.append(offsets[-1]+(2 if ord(ch)>0xffff else 1))
    lines=[0]+[m.end() for m in re.finditer("\n",source)]
    rows=lexical["rows"]
    starts=[r["start"] for r in rows]
    findings=[]; counts=Counter(); metrics=Counter()
    def add(rule,kind,message,a,b,*,utf16=False):
        if utf16:
            a,b=bisect_right(offsets,a)-1,bisect_right(offsets,b)-1
        if a>=b: return
        counts[rule]+=1
        if len(findings)>=1000:return
        line=bisect_right(lines,a)
        findings.append(dict(rule=rule,kind=kind,message=message,start=offsets[a],end=offsets[b],
                             line=line,column=a-lines[line-1]+1,text=source[a:b][:240]))
    for a,b,is_list in blocks:
        sentence_count=0
        for x,y in sentences(masked,a,b):
            tokens=list(TOKEN.finditer(masked,x,y))
            if not tokens:continue
            x,y=tokens[0].start(),tokens[-1].end()
            sentence_count+=1;metrics["sentences"]+=1;metrics["words"]+=len(tokens)
            if len(tokens)>PROFILES[profile]:
                add("5.1" if profile=="procedural" else "6.3","length_review",
                    f"Approximate count: {len(tokens)} words; profile target is {PROFILES[profile]}. Check the official counting rules.",x,y)
            for match in PASSIVE.finditer(masked,x,y):
                add("passive_candidate","language_review","Possible passive construction. Verify voice and intended meaning.",match.start(),match.end())
            # Reference POS is evidence of possible senses, not a contextual tagger.
            if profile=="procedural":
                first=tokens[0]
                j=bisect_right(starts,offsets[first.start()])-1
                if j>=0:
                    r=rows[j]; matches=r["reference_matches"]
                    parts={normalized(m["part_of_speech"]) for m in matches}
                    if r["start"]==offsets[first.start()] and r["reference_match_count"]==len(matches) and parts and parts <= {"noun","adjective","adverb","preposition","pronoun","article","determiner","conjunction"}:
                        add("5.3","language_review","Opening term has no listed verb sense. Check command form or whether this is a condition/informational sentence.",first.start(),first.end())
                for match in re.finditer(r"\band\s+([A-Za-z]+)\b",masked[x:y],re.I):
                    pos=offsets[x+match.start(1)]
                    j=bisect_right(starts,pos)-1
                    if j>=0 and rows[j]["start"]==pos and any(normalized(m["part_of_speech"])=="verb" for m in rows[j]["reference_matches"]):
                        add("5.2","language_review","Possible second action. Verify whether actions must occur together.",x+match.start(),x+match.end())
        if not is_list and sentence_count:
            metrics["paragraphs"]+=1
            if profile=="descriptive" and sentence_count>6:
                add("6.6","length_review",f"Approximately {sentence_count} sentences in this paragraph; review paragraph structure.",a,b)
    for row in rows:
        matches=row["reference_matches"]
        senses={(normalized(m["part_of_speech"]),normalized(m["meaning"])) for m in matches}
        if len(senses)>1 or row["reference_match_count"]>len(matches):
            add("sense_review","language_review","Multiple imported senses or parts of speech. Confirm the intended usage against your reference.",row["start"],row["end"],utf16=True)
    findings.sort(key=lambda r:(r["start"],r["end"],r["rule"]))
    return dict(profile=profile,version=RULES_VERSION,word_target=PROFILES[profile],metrics=dict(metrics),
                skipped=skipped,findings=findings,counts=dict(counts),findings_truncated=sum(counts.values())>len(findings),
                compliance_verified=False)
