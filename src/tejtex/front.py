import re

CLASS = re.compile(r"\\documentclass\s*(\[[^\]]*\])?\s*\{([^}]*)\}")
NAME = re.compile(r"\\([A-Za-z@]+)")
ACM = {"author": 1, "authornote": 1, "authornotemark": 0, "email": 1, "orcid": 1, "affiliation": 1, "ccsdesc": 1, "keywords": 1}
REVTEX = {"author": 1, "altaffiliation": 1, "email": 1, "homepage": 1, "thanks": 1, "affiliation": 1, "noaffiliation": 0,
          "collaboration": 1, "preprint": 1, "date": 1, "title": 1}
ELSEVIER = {"author": 1, "affiliation": 1}
VERB = ("verbatim", "verbatim*", "Verbatim", "lstlisting", "minted", "comment")
PLACE = ("department", "institution", "streetaddress", "city", "state", "postcode", "country")


def skip(t, i):
    while i < len(t):
        if t[i].isspace():
            i += 1
        elif t[i] == "%":
            k = t.find("\n", i)
            i = len(t) if k < 0 else k + 1
        else:
            break
    return i


def braces(t, i, a="{", b="}"):
    i = skip(t, i)
    if i >= len(t) or t[i] != a:
        return None, i
    d = 0
    for j in range(i, len(t)):
        if t[j] == "\\":
            continue
        if t[j] == a and t[j - 1] != "\\":
            d += 1
        elif t[j] == b and t[j - 1] != "\\":
            d -= 1
            if d == 0:
                return t[i + 1:j], j + 1
    return None, i


def commented(t, i):
    k = t.rfind("\n", 0, i) + 1
    return re.search(r"(?<!\\)%", t[k:i]) is not None


def calls(t, names, lo, hi):
    out = []
    for m in NAME.finditer(t, lo, hi):
        name = m[1]
        if name not in names or commented(t, m.start()):
            continue
        j = m.end()
        o, k = braces(t, j, "[", "]")
        if o is not None:
            j = k
        args = []
        for _ in range(names[name]):
            x, k = braces(t, j)
            if x is None:
                break
            args.append(re.sub(r"(?<!\\)%[^\n]*\n?", "", x))
            j = k
        if len(args) == names[name]:
            out.append((name, m.start(), j, o, args))
    return out


def env(t, name, lo=0):
    head = re.compile(r"\\begin\s*\{%s\}" % re.escape(name))
    tail = re.compile(r"\\end\s*\{%s\}" % re.escape(name))
    out = []
    for m in head.finditer(t, lo):
        e = tail.search(t, m.end())
        if e and not commented(t, m.start()):
            out.append((m.start(), e.end(), t[m.end():e.start()], m.end(), e.start()))
    return out


def names(ns):
    if len(ns) < 3:
        return " and ".join(ns)
    return ", ".join(ns[:-1]) + ", and " + ns[-1]


def spans(s):
    t = s.text
    m = CLASS.search(t)
    if not m:
        return []
    cls = m[2].strip()
    lo = s.body or 0
    k = t.find("\\maketitle", lo)
    hi = k if k >= 0 else len(t)
    if cls == "acmart":
        out = acm(t, lo, hi)
    elif cls.startswith("revtex"):
        out = revtex(t, lo, hi)
    elif cls == "IEEEtran":
        out = ieee(t, lo)
    elif cls == "elsarticle":
        out = elsevier(t, lo)
    else:
        return []
    bad = [(a, b) for v in VERB for a, b, x, i, j in env(t, v)]
    return [x for x in out if not any(a <= x[0] < b for a, b in bad)]


def merge(cs, groups):
    first = next(c for c in cs if c[0] == "author")
    out = [(first[1], first[2], "\\author{" + " \\and ".join(groups) + "}")]
    return out + [(a, b, "") for n, a, b, o, x in cs if (a, b) != (first[1], first[2])]


def acm(t, lo, hi):
    cs = calls(t, ACM, lo, hi)
    out = []
    people = [c for c in cs if c[0] in ("author", "authornote", "authornotemark", "email", "orcid", "affiliation")]
    if any(c[0] == "author" for c in people):
        groups, pending, cur = [], [], None
        for n, a, b, o, x in people:
            if n == "author":
                cur = {"name": x[0].strip(), "notes": [], "mails": []}
                pending.append(cur)
            elif n == "authornote" and cur:
                cur["notes"].append(x[0].strip())
            elif n == "email" and cur:
                cur["mails"].append(x[0].strip())
            elif n == "affiliation":
                if pending:
                    groups.append((pending, [x[0]]))
                    pending = []
                elif groups:
                    groups[-1][1].append(x[0])
        if pending:
            groups.append((pending, []))
        out += merge(people, [block(ps, [place(x) for x in affs]) for ps, affs in groups])
    ccs = [c for c in cs if c[0] == "ccsdesc"]
    if ccs:
        tops = {}
        for n, a, b, o, x in ccs:
            top, _, rest = x[0].partition("~")
            w = int(o) if o and o.strip().isdigit() else 300
            item = rest.strip() or top.strip()
            tops.setdefault(top.strip(), []).append("\\textbf{%s}" % item if w >= 500 else "\\textit{%s}" % item if w >= 300 else item)
        text = " ".join("• %s → %s." % (k, "; ".join(v)) for k, v in tops.items())
        out.append((ccs[0][1], ccs[0][2], "\n\n\\section*{CCS Concepts}\n%s\n\n" % text))
        out += [(a, b, "") for n, a, b, o, x in ccs[1:]]
    for n, a, b, o, x in cs:
        if n == "keywords":
            out.append((a, b, "\n\n\\section*{Keywords}\n%s\n\n" % x[0].strip()))
    for a, b, x, i, j in env(t, "CCSXML", lo):
        out.append((a, b, ""))
    out += rename(t, "teaserfigure", "\\begin{figure*}", "\\end{figure*}")
    out += rename(t, "acks", "\\section*{Acknowledgments}", "")
    return out


def rename(t, name, head, tail):
    out = []
    for a, b, x, i, j in env(t, name):
        out += [(a, i, head), (j, b, tail)]
    return out


def place(aff):
    cs = calls(aff, {k: 1 for k in PLACE}, 0, len(aff))
    if not cs:
        return [aff.strip()]
    got = {n: x[0].strip() for n, a, b, o, x in cs}
    lines = [" ".join(got[k] for k in ("department", "institution") if got.get(k))]
    where = ", ".join(got[k] for k in ("city", "state", "country") if got.get(k))
    return [x for x in lines + [where] if x]


def block(ps, affs):
    lines = ["%s%s" % (p["name"], "".join("\\thanks{%s}" % n for n in p["notes"])) for p in ps]
    mails = [m for p in ps for m in p["mails"]]
    where = [x for a in affs for x in a]
    return " \\\\ ".join(lines + where + mails if len(ps) == 1 else lines + mails + where)


def revtex(t, lo, hi):
    cs = calls(t, REVTEX, lo, hi)
    out = []
    groups, pending, cur, title = [], [], None, None
    used = []
    for c in cs:
        n, a, b, o, x = c
        if n == "title":
            title = c
            continue
        if n == "date":
            out.append((a, b, "\\date{(Dated: %s)}" % x[0].strip()))
            continue
        if n == "preprint":
            out.append((a, b, ""))
            continue
        if n == "thanks" and cur is None and title:
            out.append((title[1], title[2], "\\title{%s\\thanks{%s}}" % (title[4][0], x[0])))
            out.append((a, b, ""))
            continue
        used.append(c)
        if n == "author":
            cur = {"name": x[0].strip(), "notes": []}
            pending.append(cur)
        elif n in ("altaffiliation", "email", "homepage", "thanks") and cur:
            pre = o if o is not None else ("Also at " if n == "altaffiliation" else "")
            body = "\\url{%s}" % x[0].strip() if n == "homepage" else x[0].strip()
            cur["notes"].append(pre + body)
        elif n == "affiliation":
            if pending:
                groups.append({"people": pending, "affs": [x[0].strip()], "collab": None})
                pending = []
            elif groups:
                groups[-1]["affs"].append(x[0].strip())
        elif n == "collaboration":
            if pending:
                groups.append({"people": pending, "affs": [], "collab": None})
                pending = []
            if groups:
                groups[-1]["collab"] = x[0].strip()
    if pending:
        groups.append({"people": pending, "affs": [], "collab": None})
    if any(c[0] == "author" for c in used):
        texts = []
        for g in groups:
            ns = names(["%s%s" % (p["name"], "".join("\\thanks{%s}" % n for n in p["notes"])) for p in g["people"]])
            parts = [ns] + ([" and \\\\ ".join(g["affs"])] if g["affs"] else []) + (["(%s)" % g["collab"]] if g["collab"] else [])
            texts.append(" \\\\ ".join(parts))
        out += merge(used, texts)
    out += rename(t, "acknowledgments", "\\section*{Acknowledgments}", "")
    return out


def ieee(t, lo):
    out = []
    for a, b, x, i, j in env(t, "IEEEkeywords", lo):
        k = t.rfind("\\end{abstract}", lo, a)
        line = "\\textit{Index Terms}---%s" % " ".join(x.split())
        if k >= 0:
            out += [(k, k + len("\\end{abstract}"), "\n\n%s\n\\end{abstract}" % line), (a, b, "")]
        else:
            out.append((a, b, "\n\n%s\n\n" % line))
    for n, a, b, o, x in calls(t, {"IEEEPARstart": 2, "IEEEmembership": 1, "markboth": 2}, 0, len(t)):
        out.append((a, b, x[0] + x[1] if n == "IEEEPARstart" else "\\textit{%s}" % x[0] if n == "IEEEmembership" else ""))
    return out


def elsevier(t, lo):
    out = []
    for a, b, x, i, j in env(t, "abstract", lo)[:1]:
        out.append((a, i, "\\begin{abstract}\n\\textbf{Abstract}\n\n"))
    for a, b, x, i, j in env(t, "graphicalabstract", lo):
        out.append((a, b, "\n\n\\section*{Graphical Abstract}\n%s\n\n" % x.strip()))
    for a, b, x, i, j in env(t, "highlights", lo):
        out.append((a, b, "\n\n\\section*{Highlights}\n\\begin{itemize}\n%s\n\\end{itemize}\n\n" % x.strip()))
    for a, b, x, i, j in env(t, "keyword", lo):
        out.append((a, b, "\n\n\\textit{Keywords:} %s\n\n" % x.replace("\\sep", ",").strip()))
    cs = calls(t, ELSEVIER, lo, len(t))
    people = [x[0].strip() for n, a, b, o, x in cs if n == "author" and x[0].strip()]
    affs = []
    for n, a, b, o, x in cs:
        if n == "affiliation":
            v = x[0]
            if "=" in v:
                kv = dict((p.partition("=")[0].strip(), p.partition("=")[2].strip().strip("{}").strip()) for p in re.split(r",(?![^{]*\})", v))
                v = ", ".join(kv[k] for k in ("organization", "addressline", "city", "postcode", "state", "country") if kv.get(k))
            if v.strip():
                affs.append(v.strip())
    if any(n == "author" for n, a, b, o, x in cs):
        out += merge([c for c in cs if c[0] in ("author", "affiliation")], [" \\\\ ".join([", ".join(people)] + affs)] if people else [])
    return out
