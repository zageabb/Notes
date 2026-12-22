"""Deterministic vocabulary evidence, not grammatical analysis or certification."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import re

from sqlalchemy import or_
from .acl import workspace_id
from .dictionary import (DictionaryError, begin_dictionary_write, clean_text,
                         scope_key, term_key, validate_scope, visible_entries)
from .models import DictionaryEntry, SteReference, db

FORMAT = "notes-ste-reference-v1"
LIMIT = 100_000
TOKEN = re.compile(r"(?<!\w)[^\W_]+(?:[-’'][^\W_]+)*(?!\w)", re.UNICODE)


def normalized(value):
    return term_key(" ".join(value.split()))


def validate_pack(pack):
    if not isinstance(pack, dict) or set(pack) != {"format", "issue", "source", "entries"} or pack["format"] != FORMAT:
        raise DictionaryError("Invalid Notes STE reference JSON format.")
    issue = clean_text(pack["issue"], "Issue", 120)
    source = clean_text(pack["source"], "Source", 500)
    rows = pack["entries"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 30000:
        raise DictionaryError("Supply 1–30000 reference entries.")
    entries, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"word", "part_of_speech", "status", "meaning", "forms", "alternatives"}:
            raise DictionaryError("Each reference entry needs word, part_of_speech, status, meaning, forms and alternatives.")
        if row["status"] not in ("allowed", "not_allowed"):
            raise DictionaryError("Invalid reference entry status.")
        entry = {k: clean_text(row[k], k, limit, k != "meaning") for k,limit in
                 (("word",120),("part_of_speech",80),("meaning",1000))}
        entry["status"] = row["status"]
        for field in ("forms", "alternatives"):
            values = row[field]
            if not isinstance(values, list) or len(values) > 20:
                raise DictionaryError("At most 20 forms or alternatives per entry.")
            entry[field] = [clean_text(v, field, 120) for v in values]
        for form in [entry["word"]] + entry["forms"]:
            if not 1 <= len(form.split()) <= 8 or not all(TOKEN.fullmatch(w) for w in form.split()):
                raise DictionaryError("Reference words/forms must contain 1–8 space-separated words.")
        key = json.dumps(entry, sort_keys=True, ensure_ascii=False)
        if key in seen:
            raise DictionaryError("Duplicate reference entry.")
        seen.add(key)
        entries.append(entry)
    raw = json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(raw.encode()) > 5*1024*1024:
        raise DictionaryError("Reference exceeds 5 MiB.", 413)
    digest = hashlib.sha256(json.dumps([issue,source,entries], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(issue=issue, source=source, entries_json=raw, digest=digest)


def current_reference():
    return SteReference.query.filter_by(workspace_id=workspace_id(), scope_key=scope_key(workspace_id(),None)).first()


def reference_info(ref):
    return None if ref is None else dict(issue=ref.issue, source=ref.source, digest=ref.digest, version=ref.version,
                                          entry_count=len(json.loads(ref.entries_json)), verified=False)


def replace_reference(data):
    if not isinstance(data, dict) or set(data) != {"pack", "expected_version", "authorized"} or data["authorized"] is not True:
        raise DictionaryError("Confirm that you are authorized to store and use this reference.")
    fields = validate_pack(data["pack"])
    begin_dictionary_write()
    ref = current_reference()
    if type(data["expected_version"]) is not int or data["expected_version"] != (ref.version if ref else 0):
        raise DictionaryError("Reference changed. Reload before replacing.", 409)
    if ref is None:
        ref = SteReference(workspace_id=workspace_id(), scope_key=scope_key(workspace_id(),None), **fields)
        db.session.add(ref)
    else:
        for k,v in fields.items():
            setattr(ref,k,v)
        ref.version += 1
        ref.updated_at = datetime.utcnow()
    db.session.commit()
    return reference_info(ref)


def mask_markdown(text):
    """Preserve source indices; conservative syntax exclusions, not a full Markdown parser."""
    chars = list(text)
    excluded = Counter()
    def mask(a,b,kind):
        excluded[kind] += 1
        for i in range(a,b):
            if chars[i] not in "\r\n":
                chars[i] = "\x00"
    cursor, fence = 0, None
    for line in text.splitlines(keepends=True):
        m = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
        if fence:
            mask(cursor,cursor+len(line),"fenced_lines")
            if m and m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
                fence = None
        elif m:
            fence = m[1]
            mask(cursor,cursor+len(line),"fenced_lines")
        elif line.startswith(("    ","\t")):
            mask(cursor,cursor+len(line),"indented_lines")
        cursor += len(line)
    for kind,pattern in [
        ("front_matter", r"\A---[ \t]*\r?\n[\s\S]*?^---[ \t]*(?:\r?\n|$)"),
        ("inline_code", r"(?<!`)(`+)(?!`)[^\x00\n]*?(?<!`)\1(?!`)"),
        ("comments", r"<!--[\s\S]*?(?:-->|\Z)"),
        ("link_destinations", r"(?<=\])\((?:[^()\n]|\([^()\n]*\))*\)"),
        ("link_definitions", r"^ {0,3}\[[^\]\n]+\]:[^\n]*"),
        ("urls", r"(?i)\b(?:https?://|mailto:|www\.)[^\s<>\x00]+"),
        ("html_tags", r"</?[A-Za-z][^<>\n]*>"),
        ("entities", r"&(?:#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z]+);"),
    ]:
        masked = "".join(chars)
        for m in re.finditer(pattern, masked, re.MULTILINE):
            if "\x00" not in m.group() or kind in {"front_matter","comments"}:
                mask(m.start(),m.end(),kind)
    return "".join(chars),dict(excluded)


def check_text(content, pack=None, custom=()):
    if not isinstance(content,str) or len(content)>LIMIT:
        raise DictionaryError("Check a document of at most 100000 characters.",413)
    try:
        content.encode("utf-8")
    except UnicodeError:
        raise DictionaryError("Invalid Unicode source.") from None
    reference = defaultdict(list)
    local = defaultdict(list)
    if pack:
        for entry in pack:
            for key in set(normalized(w) for w in [entry["word"]]+entry["forms"]):
                reference[key].append(entry)
    for entry in custom:
        for key in set(normalized(w) for w in [entry.term]+json.loads(entry.forms_json)):
            local[key].append(entry)
    masked, excluded = mask_markdown(content)
    tokens = list(TOKEN.finditer(masked))
    if len(tokens)>10000:
        raise DictionaryError("Check a document of at most 10000 words.",413)
    rows, counts = [], Counter()
    report_bytes = 0
    line, line_start, cursor, i, utf16 = 1, 0, 0, 0, 0
    while i<len(tokens):
        first = tokens[i]
        start,end = first.span()
        key = normalized(first.group())
        n = 1
        for j in range(i+1,min(i+8,len(tokens))):
            gap = masked[tokens[j-1].end():tokens[j].start()]
            if not gap or not re.fullmatch(r"[ \t]+",gap):
                break
            candidate = normalized(masked[start:tokens[j].end()])
            if candidate in reference or (candidate in local and not any(normalized(t.group()) in reference for t in tokens[i:j+1])):
                key,end,n = candidate,tokens[j].end(),j-i+1
        refs, customs = reference[key],local[key]
        states = {e["status"] for e in refs}
        if len(states)>1: status = "review"
        elif states == {"not_allowed"}: status = "listed_not_allowed"
        elif states == {"allowed"}: status = "listed_allowed"
        elif any(e.state=="approved" for e in customs): status = "custom_approved"
        elif customs: status = "custom_draft"
        elif any(c.isdigit() for c in key): status = "number_or_identifier"
        else: status = "not_in_reference" if pack else "reference_missing"
        # Keep report bounded even if a term has thousands of senses.
        matches = [{k:e[k] for k in ("word","part_of_speech","status","meaning","alternatives")} for e in refs[:5]]
        # Limit repeated imported content: user sees at most 5 senses, and can consult their reference.
        chunk=content[cursor:start]
        if "\n" in chunk:
            line += chunk.count("\n")
            line_start=start-len(chunk.rsplit("\n",1)[1])
        utf16 += len(chunk.encode("utf-16-le"))//2
        length=len(content[start:end].encode("utf-16-le"))//2
        rows.append(dict(text=content[start:end],start=utf16,end=utf16+length,line=line,column=start-line_start+1,
                         word_count=n,status=status,reference_matches=matches,reference_match_count=len(refs),
                         custom_matches=[dict(term=e.term,approved=e.state=="approved",scope="document" if e.note_id else "library",
                                              id=e.id,version=e.version) for e in customs[:5]]))
        report_bytes += len(json.dumps(rows[-1],ensure_ascii=False).encode())
        if report_bytes > 5*1024*1024:
            raise DictionaryError("Vocabulary report exceeds 5 MiB; check a shorter document.",413)
        counts[status]+=n
        cursor=end
        utf16+=length
        i+=n
    return dict(rows=rows,counts=dict(counts),word_count=sum(counts.values()),excluded=excluded,
                source_digest=hashlib.sha256(content.encode()).hexdigest(),compliance_verified=False)


def review_snapshot(note_id):
    if note_id is None:
        raise DictionaryError("Select a document.")
    validate_scope(note_id)
    ref=current_reference()
    custom=visible_entries().filter(or_(DictionaryEntry.note_id.is_(None),DictionaryEntry.note_id==note_id)).order_by(DictionaryEntry.id).all()
    return json.loads(ref.entries_json) if ref else None, custom, reference_info(ref)


def review_source(content, snapshot, profile=None):
    pack,custom,info=snapshot
    result=check_text(content,pack,custom)
    if profile is not None:
        from .ste_rules import rule_report
        result["writing_rules"]=rule_report(content,result,profile)
    return {**result,"reference":info}


def check_document(note_id, content, profile=None):
    return review_source(content,review_snapshot(note_id),profile)


def backup_reference():
    ref=current_reference()
    return None if ref is None else {**reference_info(ref),"format":FORMAT,"entries":json.loads(ref.entries_json)}



def ai_evidence(note):
    """Opt-in, bounded lexical findings for the current saved document only."""
    try:
        report=check_document(note.id,note.content)
    except DictionaryError:
        return "Vocabulary report unavailable for this document.",None
    info=report["reference"]
    receipt={"reference":info,"counts":report["counts"],"source_digest":report["source_digest"]}
    header=json.dumps(receipt,ensure_ascii=False)
    lines,seen=[],set()
    for row in report["rows"]:
        if row["status"] in {"listed_allowed","number_or_identifier"}:
            continue
        key=(normalized(row["text"]),row["status"])
        if key in seen:
            continue
        seen.add(key)
        line=json.dumps({"word":row["text"],"status":row["status"],"line":row["line"],
                         "alternatives":list(dict.fromkeys(a for m in row["reference_matches"] for a in m["alternatives"]))[:10]},ensure_ascii=False)
        if len(lines)>=30 or sum(len(t)+1 for t in lines)+len(line)>6000:
            break
        lines.append(line)
    return header+"\nSelected findings (not a complete list):\n"+"\n".join(lines),receipt
