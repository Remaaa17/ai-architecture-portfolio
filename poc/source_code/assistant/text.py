"""Arabic and English text normalisation shared by ingestion and query (one version for both)."""
import re

NORMALISER_VERSION = "norm-v1"
_MAP = str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩", "ااايه0123456789")
_STOP = set("""a an the is are was be to of in on for and or i my me we you do does can could how many much what when
which who it its this that them they with at by from about per get have need please tell there if will would should
هل ما ماذا كم من في على الى عن هو هي مع او ان انا لي كيف متى اذا يوم التي الذي هذا هذه عند احصل عليه عليها""".split())


def normalise(s):
    s = re.sub(r"[\u064b-\u0652\u0640]", "", s)  # tashkeel and tatweel
    return s.translate(_MAP).lower()


def _stem(w):
    if re.match(r"[\u0600-\u06ff]", w):
        w = re.sub(r"^(وال|بال|كال|فال|لل|ال)(?=.{3})", "", w)
        return re.sub(r"(?<=.{3})(ات|ين|ون|يه|ه)$", "", w)
    if len(w) > 4:
        w = re.sub(r"(ing|ies|es|ed|s|ly)$", "", w)
    return w.rstrip("e") if len(w) > 3 else w


def terms(s):
    words = re.findall(r"[a-z0-9]+|[\u0600-\u06ff]+", normalise(s))
    return [_stem(w) for w in words if w not in _STOP]


def is_arabic(s):
    return bool(re.search(r"[\u0600-\u06ff]", s))
