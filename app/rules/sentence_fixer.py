"""Two-tier sentence fix generator.

Tier 1 applies mechanical, deterministic rewrites. Tier 2 asks a local LLM to rewrite
semantic issues. Anything not provably safe returns "" so the writer edits manually.
"""
import logging
import re
from typing import Callable, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

_CODE_SPAN = re.compile(r'(`+)(.+?)\1')
_PLACEHOLDER = re.compile(r'\{CODE_\d+\}')

CONTRACTIONS = {
    "don't": "do not", "doesn't": "does not", "won't": "will not", "can't": "cannot",
    "shouldn't": "should not", "wouldn't": "would not", "isn't": "is not",
    "aren't": "are not", "haven't": "have not", "hasn't": "has not",
    "couldn't": "could not", "didn't": "did not", "it's": "it is", "that's": "that is",
    "there's": "there is", "you're": "you are", "they're": "they are", "we're": "we are",
    "you'll": "you will", "you've": "you have", "we've": "we have",
}

WORDY = [
    (r"\bin order to\b", "to"),
    (r"\bdue to the fact that\b", "because"),
    (r"\bat this point in time\b", "now"),
    (r"\bat the present time\b", "now"),
    (r"\bin the event that\b", "if"),
    (r"\bprior to\b", "before"),
    (r"\bsubsequent to\b", "after"),
    (r"\bmake use of\b", "use"),
    (r"\bis able to\b", "can"),
]


_EXTENSIONS = (
    "json|zip|xml|yaml|yml|txt|csv|md|py|js|ts|ini|cfg|conf|log|sh|bat|exe|dll|pdf|docx|html|pem|crt|key|"
    "sql|db|tar|gz|jar|war|toml|env|properties|cer|pfx|p12|bin|iso|img"
)
# Applied in one pass with code spans so placeholders such as {CODE_0} are never re-masked.
# Prose forms like "and/or" or "he/she" deliberately do not match the path pattern.
_IDENTIFIER = re.compile("|".join([
    r"https?://[^\s,;)]*[^\s,;).!?]",
    r"(?<![\w/\\])[A-Za-z]:\\[\w\\.-]+",
    r"(?<![\w/])(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]+)*",
    r"(?<![\w/])[\w.-]+(?:/[\w.-]+){2,}",
    r"\b[\w-]+\.(?:%s)\b" % _EXTENSIONS,
    r"(?<![\w])\.(?:%s)\b" % _EXTENSIONS,
    r"\b\w+\(\)",
    r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b",
    r"\b[a-z]+(?:[A-Z][a-z0-9]+)+\b",
    r"(?<![\w-])--[A-Za-z][\w-]*",
    r"(?<![\w-])-[A-Za-z](?=[\s.,;:)]|$)",
]))
_MASKABLE = re.compile(r"(`+)(.+?)\1|" + _IDENTIFIER.pattern)


def mask_code(text: str) -> Tuple[str, Dict[str, str]]:
    code_map: Dict[str, str] = {}

    def _repl(m):
        key = "{CODE_%d}" % len(code_map)
        code_map[key] = m.group(0)
        return key

    return _MASKABLE.sub(_repl, text), code_map


def unmask_code(text: str, code_map: Dict[str, str]) -> str:
    for key, value in code_map.items():
        text = text.replace(key, value)
    return text


def _match_case(original: str, replacement: str) -> str:
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def _fix_ui_control(s: str) -> str:
    s = re.sub(r"\b((?i:click|select|press|tap))\s+on\s+(?i:(?:the|a)\s+)?", r"\1 ", s)
    return re.sub(
        r"\b((?i:click|select|press|tap))\s+(?i:the|a)\s+([A-Z][\w-]*(?:\s[A-Z][\w-]*)*)\s+(?i:button|icon|tab|tile|field|menu)\b",
        r"\1 \2", s)


def _fix_capitalization(s: str) -> str:
    if s.lstrip().startswith("{CODE_"):
        return s
    return re.sub(r"^(\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s, count=1)


_PLURAL_SUBJECT = re.compile(r"(?:\b(?:they|we|you|these|those|and|both|i)|[^s]s)\s*$", re.IGNORECASE)
_TENSE_VERBS = {"display": "displays", "appear": "appears", "open": "opens", "close": "closes",
                "start": "starts", "stop": "stops", "save": "saves"}


def _fix_simple_tense(s: str) -> str:
    # Third-person singular only; a plural or unknown subject would need "start", not "starts"
    def _repl(m):
        if _PLURAL_SUBJECT.search(s[:m.start()]) or not s[:m.start()].strip():
            return m.group(0)
        return _TENSE_VERBS[m.group(1).lower()]

    s = re.sub(r"\bwill (" + "|".join(_TENSE_VERBS) + r")\b", _repl, s, flags=re.IGNORECASE)
    return re.sub(r"\bshall be\b", "is", s, flags=re.IGNORECASE) if " and " not in s else s


def _fix_contractions(s: str) -> str:
    pattern = r"\b(" + "|".join(re.escape(k) for k in CONTRACTIONS) + r")\b"
    return re.sub(pattern, lambda m: _match_case(m.group(0), CONTRACTIONS[m.group(0).lower()]), s,
                  flags=re.IGNORECASE)


def _fix_wordy(s: str) -> str:
    for pattern, repl in WORDY:
        s = re.sub(pattern, lambda m, r=repl: _match_case(m.group(0), r), s, flags=re.IGNORECASE)
    return s


def _fix_oxford(s: str) -> str:
    # Single-word items only; skip sentence-opening discourse markers ("However, this and that")
    return re.sub(
        r"(?:(?<=\s)|^)(?!(?:however|therefore|thus|also|then|next|finally|first|second|note|otherwise|additionally|moreover|instead)\b)(\w+, \w+) (and|or) (?=\w)",
        r"\1, \2 ", s, flags=re.IGNORECASE)


def _fix_heading_colon(s: str) -> str:
    return re.sub(r"\s*:\s*$", "", s)


def _recapitalize(s: str) -> str:
    return re.sub(r"^(\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s, count=1) \
        if not s.lstrip().startswith("{CODE_") else s


def _fix_latin_abbreviations(s: str) -> str:
    s = re.sub(r"\be\.\s?g\.", "for example", s, flags=re.IGNORECASE)
    return re.sub(r"\bi\.e\.", "that is", s, flags=re.IGNORECASE)


def _fix_please(s: str) -> str:
    return _recapitalize(re.sub(r"\bplease\s+", "", s, flags=re.IGNORECASE))


def _fix_simply(s: str) -> str:
    return _recapitalize(re.sub(r"\bsimply\s+", "", s, flags=re.IGNORECASE))


def _fix_leading_filler(s: str) -> str:
    # Only sentence-initial "Therefore," style fillers; mid-sentence use carries meaning
    return _recapitalize(re.sub(r"^\s*(?:therefore|furthermore|for that reason),\s*", "", s, flags=re.IGNORECASE))


def _fix_you_should(s: str) -> str:
    # "You should click Save." -> "Click Save."; leave "should not" for the writer
    return _recapitalize(re.sub(r"^\s*you should (?!not\b|never\b)", "", s, flags=re.IGNORECASE))


def _fix_weak_it_is(s: str) -> str:
    # Only mandatory wording; "possible"/"recommended" would change the strength of the statement
    return _recapitalize(re.sub(r"^\s*it is (?:important|necessary|required) to\s+", "", s, flags=re.IGNORECASE))


_AFTER_BE_OR_DETERMINER = re.compile(
    r"\b(?:am|is|are|was|were|be|been|being|the|a|an|your|my|our|its|their|this|that|initial)\s+$", re.IGNORECASE)

_PHRASAL = {
    "set up": "configure", "sets up": "configures", "setting up": "configuring",
    "turn on": "enable", "turns on": "enables", "turned on": "enabled", "turning on": "enabling",
    "turn off": "disable", "turns off": "disables", "turned off": "disabled", "turning off": "disabling",
    "log in": "sign in", "logs in": "signs in", "logged in": "signed in", "logging in": "signing in",
    "log out": "sign out", "logs out": "signs out", "logged out": "signed out", "logging out": "signing out",
    "carry out": "perform", "carries out": "performs", "carried out": "performed", "carrying out": "performing",
    "shut down": "stop", "shuts down": "stops", "shut downs": "stops", "shutting down": "stopping",
}


def _fix_phrasal_verbs(s: str) -> str:
    # Skipped after be-verbs or determiners: "was set up" / "the set up" are participle or noun uses
    pattern = r"\b(" + "|".join(re.escape(k) for k in sorted(_PHRASAL, key=len, reverse=True)) + r")\b"

    def _repl(m):
        if _AFTER_BE_OR_DETERMINER.search(s[:m.start()]):
            return m.group(0)
        return _match_case(m.group(0), _PHRASAL[m.group(0).lower()])

    return re.sub(pattern, _repl, s, flags=re.IGNORECASE)


_JARGON = {"utilize": "use", "utilizes": "uses", "utilized": "used", "utilizing": "using",
           "utilise": "use", "utilises": "uses", "utilised": "used", "utilising": "using",
           "leverage": "use", "leverages": "uses", "leveraged": "used", "leveraging": "using",
           "facilitate": "enable", "facilitates": "enables", "facilitated": "enabled", "facilitating": "enabling",
           "optimize": "improve", "optimizes": "improves", "optimized": "improved", "optimizing": "improving",
           "optimise": "improve", "optimises": "improves", "optimised": "improved", "optimising": "improving",
           "paradigm": "model", "robust": "reliable"}


def _fix_jargon(s: str) -> str:
    # "implement" and "synergy" are left out: no single replacement fits every context
    pattern = r"\b(" + "|".join(_JARGON) + r")\b"
    return re.sub(pattern, lambda m: _match_case(m.group(0), _JARGON[m.group(0).lower()]), s, flags=re.IGNORECASE)


def _fix_adverbs(s: str) -> str:
    # "just in time/case" and "just as" are idioms, so "just" is kept there
    s = re.sub(r"\b(?:simply|easily|quickly|basically|really|actually|extremely|very|just(?!\s+(?:in|as|now)\b))\s+",
               "", s, flags=re.IGNORECASE)
    return _recapitalize(s)


def _fix_modal_you(s: str) -> str:
    # "You may/could click Save." -> "You can click Save."; "You should ..." -> imperative
    s = re.sub(r"\b(you)\s+(?:may|could)\s+(?!not\b)", lambda m: m.group(1) + " can ", s, flags=re.IGNORECASE)
    return _fix_you_should(s)


_GENDER = [
    (r"\bhe\s*/\s*she\b|\bhe or she\b|\bshe or he\b|\bshe\s*/\s*he\b", "they"),
    (r"\bhis\s*/\s*her\b|\bhis or her\b|\bher or his\b|\bher\s*/\s*his\b", "their"),
    (r"\bhim\s*/\s*her\b|\bhim or her\b|\bher or him\b|\bher\s*/\s*him\b", "them"),
    (r"\bmankind\b", "humankind"),
    (r"\bmanmade\b", "artificial"),
    (r"\bman-hours\b", "work-hours"),
]


def _fix_gender(s: str) -> str:
    # Lone "he"/"his"/"her" are left alone: replacing them needs the whole sentence restructured
    for pat, repl in _GENDER:
        s = re.sub(pat, lambda m, r=repl: _match_case(m.group(0), r), s, flags=re.IGNORECASE)
    return s


def _fix_action_split(s: str) -> str:
    # Split explicit sequential actions without guessing at plain "and" clauses.
    text = s.strip()
    parts = re.split(r"\s+and\s+then\s+", text, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        first, second = parts[0].rstrip(" ,;"), parts[1].strip()
        if not first or not second:
            return s
        if not re.search(r"[.!?]$", first):
            first += "."
        parts = [first, _recapitalize(second)]
    else:
        # "Click Save. Then close the dialog." -> numbered steps
        parts = re.split(r"(?<=[.!?])\s+(?:Then|Next|After that|Subsequently),?\s+", text)
    if len(parts) < 2:
        return s
    return "\n".join(f"{i}. {_recapitalize(p)}" for i, p in enumerate(parts, 1))


def _fix_long_sentence(s: str) -> str:
    if len(s.split()) < 22:
        return s
    # Split only when both halves are long enough to be independent clauses (not a list)
    m = re.search(r";\s+([a-z])", s)
    if m and len(s[:m.start()].split()) >= 6 and len(s[m.end() - 1:].split()) >= 6:
        first = s[:m.start()].rstrip()
        second = _recapitalize(s[m.end() - 1:])
        return first + ". " + second

    m = re.search(
        r"(?:,\s*|\s+)and\s+then\s+"
        r"(?P<second>(?:it|they|we|you|he|she|this|that|these|those|(?:the|a|an)\s+\w+)\b.*)",
        s,
        flags=re.IGNORECASE,
    )
    if m:
        first = s[:m.start()].rstrip(" ,;")
        second = m.group("second").strip()
        if len(first.split()) >= 6 and len(second.split()) >= 2:
            return first + ". Then " + second
    return s


_IRREGULAR_VERBS = {
    # base: (3rd person singular, past participle, simple past)
    "write": ("writes", "written", "wrote"), "overwrite": ("overwrites", "overwritten", "overwrote"),
    "send": ("sends", "sent", "sent"), "build": ("builds", "built", "built"),
    "run": ("runs", "run", "ran"), "set": ("sets", "set", "set"), "read": ("reads", "read", "read"),
    "show": ("shows", "shown", "showed"), "give": ("gives", "given", "gave"),
    "take": ("takes", "taken", "took"), "choose": ("chooses", "chosen", "chose"),
    "bind": ("binds", "bound", "bound"), "hold": ("holds", "held", "held"),
    "keep": ("keeps", "kept", "kept"), "make": ("makes", "made", "made"),
}
_REGULAR_VERBS = (
    "save store create delete receive encrypt decrypt process validate display generate install configure "
    "manage control monitor log execute start stop update upgrade load transmit publish subscribe provide use "
    "define call trigger handle block check verify authenticate authorize parse return open close import export "
    "collect sign analyze deploy remove add convert compress scan detect restart refresh retrieve record assign "
    "activate enable disable require support determine perform issue initiate forward route cache protect secure "
    "schedule apply replace rename copy move map track report test submit discard drop reject accept approve "
    "produce evaluate access establish connect launch reset resolve register synchronize"
).split()
_DOUBLED_FINAL = {"stop", "log", "map", "scan", "drop", "submit", "transmit"}


def _build_verb_forms() -> Dict[str, Tuple[str, str, str, str]]:
    """participle or past form -> (base, 3sg, participle, past)."""
    table: Dict[str, Tuple[str, str, str, str]] = {}
    for base, (third, participle, past) in _IRREGULAR_VERBS.items():
        entry = (base, third, participle, past)
        table[participle] = entry
    for b in _REGULAR_VERBS:
        if re.search(r"(s|x|z|ch|sh)$", b):
            third = b + "es"
        elif re.search(r"[^aeiou]y$", b):
            third = b[:-1] + "ies"
        else:
            third = b + "s"
        if b.endswith("e"):
            past = b + "d"
        elif re.search(r"[^aeiou]y$", b):
            past = b[:-1] + "ied"
        elif b in _DOUBLED_FINAL:
            past = b + b[-1] + "ed"
        else:
            past = b + "ed"
        table[past] = (b, third, past, past)
    return table


_VERB_FORMS = _build_verb_forms()
_PASSIVE_RE = re.compile(
    r"^(?P<subj>.+?)\s+(?P<aux>is|are|was|were|will be|can be|could be|must be|should be|may be|has been|have been)"
    r"\s+(?P<part>[a-z]+)\s+by\s+(?P<agent>.+?)(?P<end>[.!?]?)$", re.IGNORECASE)
_DETERMINERS = {"the", "a", "an", "this", "these", "those", "each", "all", "your", "our", "their", "its"}
_NP_STOP = {
    "and", "or", "but", "that", "which", "who", "whom", "when", "while", "if", "because", "to", "of", "in", "on",
    "with", "for", "from", "not", "no", "is", "are", "was", "were", "be", "been", "by", "then", "also", "using",
    "via", "after", "before", "during", "so", "as", "than", "it", "they", "you", "we", "he", "she", "there", "here",
}
_AMBIGUOUS_NUMBER = {"data", "software", "firmware", "hardware", "middleware", "staff", "media", "series", "news"}
_WORD_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9-]*|\{CODE_\d+\})$")


def _np_words(text: str, min_words: int, max_words: int):
    words = text.split()
    if not (min_words <= len(words) <= max_words):
        return None
    if any(not _WORD_RE.match(w) or w.lower() in _NP_STOP for w in words):
        return None
    return words


def _agent_is_plural(words) -> Optional[bool]:
    first = words[0].lower()
    if first in {"these", "those"}:
        return True
    last = words[-1].lower()
    if last.startswith("{code_") or last in _AMBIGUOUS_NUMBER:
        return None
    return last.endswith("s") and not last.endswith(("ss", "us", "is"))


def _fix_passive_by_agent(s: str) -> str:
    """Rewrite only "<det> <noun phrase> is <participle> by <agent>"; anything else is left for review."""
    m = _PASSIVE_RE.match(s.strip())
    if not m:
        return s
    entry = _VERB_FORMS.get(m.group("part").lower())
    subj = _np_words(m.group("subj"), 2, 5)
    agent = _np_words(m.group("agent"), 1, 4)
    if not entry or not subj or not agent or subj[0].lower() not in _DETERMINERS:
        return s
    if agent[0].lower() in _DETERMINERS and len(agent) < 2:
        return s
    base, third, participle, past = entry
    aux = m.group("aux").lower()
    needs_number = aux in {"is", "are", "has been", "have been"}
    plural = _agent_is_plural(agent)
    if needs_number and plural is None:
        return s

    if aux in {"is", "are"}:
        verb = base if plural else third
    elif aux in {"was", "were"}:
        verb = past
    elif aux in {"has been", "have been"}:
        verb = f"{'have' if plural else 'has'} {participle}"
    else:
        verb = f"{aux.split()[0]} {base}"

    new_subject = " ".join(agent)
    new_subject = new_subject[0].upper() + new_subject[1:]
    obj = " ".join(subj)
    obj = obj[0].lower() + obj[1:]
    return f"{new_subject} {verb} {obj}{m.group('end')}"


TIER1: Dict[str, Callable[[str], str]] = {
    "PASSIVE_001": _fix_passive_by_agent,
    "UI_001": _fix_ui_control,
    "UI_002": _fix_ui_control,
    "CONTRACTION_001": _fix_contractions,
    "WORDY_001": _fix_wordy,
    "REDUNDANT_001": _fix_wordy,
    "OXFORD_001": _fix_oxford,
    "TENSE_001": _fix_simple_tense,
    "PVERB_001": _fix_phrasal_verbs,
    "JARGON_001": _fix_jargon,
    "ADV_001": _fix_adverbs,
    "TENSE_002": _fix_modal_you,
    "GENDER_001": _fix_gender,
    "ACTION_001": _fix_action_split,
    "LIST_001": _fix_action_split,
    "LONG_001": _fix_long_sentence,
}

# Checkers that emit message text but no rule_id are mapped onto a rule here
MESSAGE_TO_RULE_ID = [
    ("passive voice", "PASSIVE_001"),
    ("long sentence", "LONG_001"),
    ("long conditional", "LONG_001"),
]

# Used when a legacy rule supplies only message text and no rule_id
KEYWORD_HANDLERS = [
    (("click on", "ui element", "ui action", "ui label", "button"), _fix_ui_control),
    (("phrasal verb",), _fix_phrasal_verbs),
    (("corporate jargon",), _fix_jargon),
    (("adverbs that reduce precision", "'very' detected", "adverb '"), _fix_adverbs),
    (("contraction",), _fix_contractions),
    (("wordy", "in order to"), _fix_wordy),
    (("oxford", "serial comma"), _fix_oxford),
    (("capital letter",), _fix_capitalization),
    (("future tense",), _fix_simple_tense),
    (("'e.g.'", "latin abbreviations"), _fix_latin_abbreviations),
    (("unnecessary 'please'",), _fix_please),
    (("'simply'",), _fix_simply),
    (("'for that reason'", "'therefore'", "'furthermore'"), _fix_leading_filler),
    (("avoid 'should'",), _fix_you_should),
    (("it is [adjective]",), _fix_weak_it_is),
    (("negative contractions", "positive contractions"), _fix_contractions),
]

# Only safe on headings, so they are gated on tag_name
HEADING_ONLY = {
    "LIST_002": _fix_heading_colon,
    "PUNCT_001": _fix_heading_colon,
    "HEADING_COLON": _fix_heading_colon,
}

TIER2_RULES = {"PASSIVE_001", "TENSE_001"}

_RULES_JSON_CACHE: Optional[Dict[str, dict]] = None


def _load_rules_json_map() -> Dict[str, dict]:
    global _RULES_JSON_CACHE
    if _RULES_JSON_CACHE is None:
        import json
        import os
        try:
            with open(os.path.join(os.path.dirname(__file__), "rules.json"), "r", encoding="utf-8") as f:
                _RULES_JSON_CACHE = {r["rule_id"].upper(): r for r in json.load(f) if "rule_id" in r}
        except Exception as e:
            logger.debug(f"rules.json load failed: {e}")
            _RULES_JSON_CACHE = {}
    return _RULES_JSON_CACHE

SYSTEM_PROMPT = (
    "You are a technical-writing rewriter. Rewrite ONLY the given sentence to satisfy the rule. "
    "Keep every {CODE_N} placeholder intact. Do not add facts. "
    "Return ONLY the rewritten sentence, nothing else."
)


def _fix_instruction(rule_id: str) -> str:
    try:
        from .rule_remediations import RULE_REMEDIATIONS
        for r in RULE_REMEDIATIONS:
            if r.get("id") == rule_id:
                return r.get("fix_instruction", "")
    except Exception as e:
        logger.debug(f"Remediation lookup failed: {e}")
    rule = _load_rules_json_map().get((rule_id or "").upper())
    if rule:
        parts = [rule.get("suggestion") or rule.get("message", "")]
        if rule.get("example_violation") and rule.get("example_correction"):
            parts.append(f"Example: '{rule['example_violation']}' -> '{rule['example_correction']}'")
        return " | ".join(p for p in parts if p)
    return ""


def _remote_llm_settings():
    """Opt-in only: DOC_SCANNER_LLM=on plus an API key. Works with any OpenAI-compatible endpoint."""
    import os
    if os.environ.get("DOC_SCANNER_LLM", "").strip().lower() not in {"on", "1", "true", "yes"}:
        return None
    key = os.environ.get("DOC_SCANNER_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    base = (os.environ.get("DOC_SCANNER_LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    if not base.startswith("https://"):
        logger.warning("DOC_SCANNER_LLM_BASE_URL must use https; remote LLM disabled")
        return None
    model = os.environ.get("DOC_SCANNER_LLM_MODEL") or "gpt-4o-mini"
    return key, base, model


_LLM_CACHE: Dict[Tuple[str, str], str] = {}


def _remote_llm_rewrite(masked: str, instruction: str) -> str:
    import json
    import urllib.request

    settings = _remote_llm_settings()
    if not settings:
        return ""
    cache_key = (masked, instruction)
    if cache_key in _LLM_CACHE:
        return _LLM_CACHE[cache_key]
    key, base, model = settings
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": 200,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Rule: {instruction}\nSentence: {masked}"},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(base + "/chat/completions", data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            text = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
        out = text.strip().strip('"').strip()
    except Exception as e:
        # The key is never logged
        logger.warning(f"Remote LLM rewrite failed: {type(e).__name__}")
        out = ""
    _LLM_CACHE[cache_key] = out
    return out


def _llm_rewrite(masked: str, rule_id: str, issue_text: str) -> str:
    instruction = _fix_instruction(rule_id) or issue_text
    if _remote_llm_settings():
        return _remote_llm_rewrite(masked, instruction)
    try:
        from ollama import Client
    except ImportError:
        return ""
    try:
        client = Client(timeout=20)
        resp = client.chat(model="llama3", messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Rule: {instruction}\nSentence: {masked}"},
        ])
        return resp["message"]["content"].strip().strip('"').strip()
    except Exception as e:
        logger.warning(f"LLM rewrite unavailable: {e}")
        return ""


_VAGUE_PLACEHOLDERS = {
    "several": "[number]", "some": "[number]", "many": "[number]", "few": "[number]",
    "numerous": "[number]", "various": "[names of items]", "multiple": "[number]",
    "stuff": "[specific items]", "things": "[specific items]", "something": "[specific item]",
    "somehow": "[specify how]", "somewhat": "[specify degree]", "etc.": "[complete list]",
}


def _draft_passive_without_actor(masked: str) -> str:
    """"The file is saved." -> "[Actor] saves the file."; the writer must supply the actor."""
    m = re.match(
        r"^(?P<subj>.+?)\s+(?P<aux>is|are|was|were|will be|can be|could be|must be|should be|may be|has been|have been)"
        r"\s+(?P<part>[a-z]+?)(?P<end>[.!?]?)$", masked.strip(), flags=re.IGNORECASE)
    if not m or re.search(r"\bby\b", masked, flags=re.IGNORECASE):
        return ""
    entry = _VERB_FORMS.get(m.group("part").lower())
    subj = _np_words(m.group("subj"), 1, 6)
    if not entry or not subj:
        return ""
    base, third, participle, past = entry
    aux = m.group("aux").lower()
    if aux in {"is", "are"}:
        verb = third
    elif aux in {"was", "were"}:
        verb = past
    elif aux in {"has been", "have been"}:
        verb = f"has {participle}"
    else:
        verb = f"{aux.split()[0]} {base}"
    obj = " ".join(subj)
    # A bare first word is only lowercased when it looks like a common plural, to protect proper nouns
    first = subj[0]
    plural_like = first.endswith("s") and not first.endswith(("ss", "us", "is")) and not first.isupper()
    if first.lower() in _DETERMINERS or (plural_like and not first.startswith("{")):
        obj = obj[0].lower() + obj[1:]
    return f"[Actor] {verb} {obj}{m.group('end')}"


def generate_draft_template(sentence: str, issue_text: str = "") -> str:
    """Editable draft with a [placeholder] where the writer must add a fact; never auto-applicable."""
    issue = (issue_text or "").lower()
    masked, code_map = mask_code(sentence)
    if "passive" in issue:
        draft = _draft_passive_without_actor(masked)
        return unmask_code(draft, code_map) if draft else ""
    if "vague" not in issue:
        return ""
    m = re.search(r"vague term '([^']+)'", issue_text, flags=re.IGNORECASE)
    terms = [m.group(1).lower()] if m else list(_VAGUE_PLACEHOLDERS)
    for term in terms:
        placeholder = _VAGUE_PLACEHOLDERS.get(term)
        if not placeholder:
            continue
        pat = r"(?<![\w.])" + re.escape(term) + (r"" if term.endswith(".") else r"\b")
        new, n = re.subn(pat, lambda mm: placeholder, masked, count=1, flags=re.IGNORECASE)
        if n:
            return unmask_code(new, code_map)
    return ""


def generate_sentence_fix(sentence: str, rule_id: str = "", issue_text: str = "",
                          llm: Optional[Callable[[str, str, str], str]] = None,
                          tag_name: str = "p") -> str:
    """Return a rewritten sentence, or "" when no safe fix is available."""
    if not sentence or not (rule_id or issue_text):
        return ""
    rule_id = (rule_id or "").upper()
    msg = (issue_text or "").lower()
    is_heading = (tag_name or "").lower().startswith("h")
    masked, code_map = mask_code(sentence)

    if not rule_id or rule_id == "TECHNICAL_STYLE":
        for phrase, mapped in MESSAGE_TO_RULE_ID:
            if phrase in msg:
                rule_id = mapped
                break

    if rule_id in HEADING_ONLY or ("colon" in msg and "heading" in msg):
        fixed = _fix_heading_colon(masked) if is_heading else ""
    elif rule_id in TIER1:
        fixed = TIER1[rule_id](masked)
    else:
        fixed = ""
        if not rule_id or rule_id == "TECHNICAL_STYLE":
            # An issue may carry several "|"-joined messages; apply every matching handler
            fixed = masked
            for keywords, handler in KEYWORD_HANDLERS:
                if any(k in msg for k in keywords):
                    fixed = handler(fixed)
            if fixed == masked:
                fixed = ""

    # Tier 2 only when Tier 1 produced nothing for a semantic rule
    if (not fixed or fixed == masked) and rule_id in TIER2_RULES:
        llm_out = (llm or _llm_rewrite)(masked, rule_id, issue_text)
        # Every placeholder must survive exactly, otherwise code could be lost or altered
        if (llm_out and sorted(_PLACEHOLDER.findall(llm_out)) == sorted(code_map)
                and "\n" not in llm_out.strip() and len(llm_out) <= max(len(masked) * 3, 200)):
            fixed = llm_out

    if not fixed:
        return ""

    result = unmask_code(fixed, code_map).strip()
    if not result or result == sentence.strip():
        return ""
    return result
