import re

def parse_srt(s: str):
    # Very small SRT parser for our use: returns list of (start_sec, text)
    lines = s.replace("\r","").split("\n")
    out = []
    i = 0
    while i < len(lines):
        # Skip index line
        if re.match(r'^\d+$', lines[i].strip()):
            i += 1
        # Time line
        if i < len(lines) and '-->' in lines[i]:
            tline = lines[i].strip(); i += 1
            m = re.match(r'(?P<s>\d\d:\d\d:\d\d,\d\d\d)\s*-->\s*(?P<e>\d\d:\d\d:\d\d,\d\d\d)', tline)
            if not m:
                continue
            def to_sec(ts):
                h,mn,sec_ms = ts.split(':')
                sec, ms = sec_ms.split(',')
                return int(h)*3600 + int(mn)*60 + int(sec) + int(ms)/1000.0
            start = to_sec(m.group('s'))
            # Gather text until blank
            buff = []
            while i < len(lines) and lines[i].strip() != "":
                buff.append(lines[i])
                i += 1
            # skip blank
            while i < len(lines) and lines[i].strip() == "":
                i += 1
            text = "\n".join(buff).strip()
            if text:
                out.append((start, text))
        else:
            i += 1
    return out

def parse_vtt(s: str):
    # Very small WebVTT parser: lines with "mm:ss.mmm -->"
    out = []
    cur = []
    times = None
    def to_sec_vtt(ts):
        parts = ts.split(':')
        if len(parts) == 3:
            h, m, s = parts
        else:
            h = 0; m, s = parts
        s, ms = (s.split('.') + ['0'])[:2]
        return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000.0
    for line in s.replace("\r","").split("\n"):
        if '-->' in line:
            times = line.strip()
            if cur:
                # flush previous
                text = "\n".join(cur).strip()
                if text and prev_start is not None:
                    out.append((prev_start, text))
                cur = []
            try:
                start = times.split('-->')[0].strip()
                prev_start = to_sec_vtt(start)
            except Exception:
                prev_start = None
        elif line.strip() == "" and cur:
            text = "\n".join(cur).strip()
            if text and prev_start is not None:
                out.append((prev_start, text))
            cur = []
            prev_start = None
        else:
            cur.append(line)
    if cur and prev_start is not None:
        out.append((prev_start, "\n".join(cur).strip()))
    return out
