"""Names of comparison products must not come back into this public repo.

The names are stored as hashes, so that this file does not hold them either. A new name is added with
    python3 tools/test_ref_names.py add "some product"
"""
import hashlib, os, re, subprocess, sys, unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ref_names

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LIST = os.path.join(ROOT, "tools", "ref_names.hashes")
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")
TEXT = (".rs .py .md .html .js .mjs .json .jsonl .toml .yml .yaml .txt .csv .swift .sh .css .gitignore").split()


def key(words):
    return hashlib.sha256(b"pms " + "".join(words).lower().encode()).hexdigest()[:16]


def banned():
    with open(LIST) as f:
        return set(f.read().split())


def found(text, bad, seen):
    """Single words, whole letter runs and pairs of words in `text` that are on the list."""
    out = set()
    for run in set(re.findall(r"[A-Za-z][A-Za-z0-9]*(?:[ _.-][A-Za-z][A-Za-z0-9]*)*", text)):
        parts = re.split(r"[ _.-]", run)
        words = [w for p in parts for w in WORD.findall(p)]
        for w in parts + words + [a + b for s in (parts, words) for a, b in zip(s, s[1:])]:
            w = w.lower()
            if w not in seen:
                seen[w] = key([w]) in bad
            if seen[w]:
                out.add(w)
    return out


class RefNames(unittest.TestCase):
    def test_no_product_names(self):
        bad, seen, hits = banned(), {}, []
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
        for f in files:
            names = found(f, bad, seen)
            path = os.path.join(ROOT, f)
            if f.endswith(tuple(TEXT)) and os.path.isfile(path):
                with open(path, encoding="utf-8", errors="replace") as h:
                    # long unbroken runs are embedded audio and pictures
                    names |= found(re.sub(r"[A-Za-z0-9+/=]{200,}", " ", h.read()), bad, seen)
            hits += [f"{f}: {n}" for n in sorted(names)]
        self.assertEqual(hits, [], "use the neutral names, see tools/ref_names.py")

    def test_real_and_neutral_undo_each_other(self):
        with patch.object(ref_names, "PAIRS", [["ref_x", "maker_x"]]):
            self.assertEqual(ref_names.real("/no/such/ref_x/a.wav"), "/no/such/maker_x/a.wav")
            self.assertEqual(ref_names.neutral("/no/such/maker_x/a.wav"), "/no/such/ref_x/a.wav")


if __name__ == "__main__":
    if sys.argv[1:2] == ["add"]:
        new = banned() | {key(re.split(r"[ _.-]", n)) for n in sys.argv[2:]}
        with open(LIST, "w") as f:
            f.write("\n".join(sorted(new)) + "\n")
    else:
        unittest.main()
