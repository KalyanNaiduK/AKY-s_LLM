import argparse
import re
import sys
import time
import unicodedata

# --- Pre-compiled patterns (compiled once = fast) ---------------------------
QUOTE_MAP = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2026": "...", "\u00a0": " ", "\u200b": "", "\ufeff": "",
})
CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
NON_ASCII_RE = re.compile(r"[^\x00-\x7f]")
# split after . ! ? followed by space, or right after full-width CJK enders
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|(?<=[\u3002\uff01\uff1f\uff61])")
MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
WORD_RE = re.compile(r"[a-z']+")

STOPWORDS = frozenset(
    "the of and to a in is it that for was on with as be at by this have from "
    "or an are not but had his her they you we he she his were which their will "
    "would there been has more if no do can what when who so up out about than "
    "them its into only other time some could these then our also my your".split()
)


def is_foreign_letter(ch: str, allow_latin: bool) -> bool:
    """True if a non-ASCII char is a letter we want to reject."""
    if not ch.isalpha():
        return False  # emoji, symbols, punctuation -> will be stripped, not rejected
    if allow_latin:
        try:
            return not unicodedata.name(ch).startswith("LATIN")
        except ValueError:
            return True
    return True


def looks_english(sentence: str) -> bool:
    """Cheap stop-word test for ASCII-only sentences (used with --strict)."""
    words = WORD_RE.findall(sentence.lower())
    if len(words) < 6:          # too short to judge reliably -> keep
        return True
    hits = sum(1 for w in words if w in STOPWORDS)
    return hits / len(words) >= 0.15


def clean_line(line: str, strict: bool, allow_latin: bool) -> str:
    line = line.translate(QUOTE_MAP)
    line = CONTROL_RE.sub("", line)

    # Fast path: pure ASCII line (the vast majority of English text)
    if not NON_ASCII_RE.search(line):
        if strict:
            sents = [s for s in SENT_SPLIT_RE.split(line) if s and looks_english(s)]
            line = " ".join(sents)
        return MULTI_SPACE_RE.sub(" ", line).strip()

    kept = []
    for sent in SENT_SPLIT_RE.split(line):
        if not sent:
            continue
        non_ascii = NON_ASCII_RE.findall(sent)
        if any(is_foreign_letter(c, allow_latin) for c in non_ascii):
            continue  # contains CJK / Cyrillic / etc. -> drop whole sentence
        if non_ascii:
            # strip emojis & symbols, keep allowed Latin accents if requested
            if allow_latin:
                sent = "".join(c for c in sent if c.isascii() or c.isalpha())
            else:
                sent = NON_ASCII_RE.sub("", sent)
        if strict and not looks_english(sent):
            continue
        kept.append(sent.strip())
    return MULTI_SPACE_RE.sub(" ", " ".join(kept)).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description="Keep only English text from a large file.")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--strict", action="store_true",
                    help="also drop ASCII-only non-English sentences (stop-word test)")
    ap.add_argument("--latin", action="store_true",
                    help="keep Latin-script accented letters (e.g. cafe, naive)")
    ap.add_argument("--min-letters", type=int, default=3,
                    help="drop non-blank lines with fewer ASCII letters than this")
    args = ap.parse_args()

    t0 = time.time()
    total = kept = 0
    prev_blank = True  # avoids leading blank lines

    with open(args.input, "r", encoding="utf-8", errors="ignore", buffering=1 << 20) as fin, \
         open(args.output, "w", encoding="utf-8", newline="\n", buffering=1 << 20) as fout:
        write = fout.write
        for raw in fin:
            total += 1
            was_blank = not raw.strip()
            if was_blank:
                if not prev_blank:       # keep a single paragraph break
                    write("\n")
                    prev_blank = True
                continue

            cleaned = clean_line(raw, args.strict, args.latin)
            if not cleaned:
                continue                 # whole line was foreign/emoji -> skip
            if sum(c.isalpha() for c in cleaned) < args.min_letters:
                continue                 # leftover junk like "-" or "..."

            write(cleaned)
            write("\n")
            kept += 1
            prev_blank = False

            if total % 500_000 == 0:
                print(f"  {total:,} lines processed...", file=sys.stderr)

    print(f"Done in {time.time() - t0:.1f}s | lines read: {total:,} | lines kept: {kept:,}")


if __name__ == "__main__":
    main()