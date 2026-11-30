"""VIDEX (official German visa application form, videx.diplo.de): questions, input cleanup, validation.

Field ids are the element ids of the official web form (mapped 2026-11-29). Validation rules and dropdown
lists come live from the form's own public API, so they stay in sync when VIDEX changes them.
No personal data is logged here."""
import re, threading, time, unicodedata, difflib
from datetime import date, datetime
from typing import Callable, Optional

import httpx

from config import log

BASE = "https://videx.diplo.de/videx"
FORMS = {
    "national": {"enum": "LANGFRISTIGER_AUFENTHALT",
                 "url": f"{BASE}/visum-erfassung/de/videx-langfristiger-aufenthalt"},
}
VISA_TYPES = {
    "skilled":   {"label": "💼 Skilled worker (national D visa)", "form": "national", "ready": True},
    "language":  {"label": "🗣 Language course (national D visa)", "form": "national", "ready": True},
    "jobseeker": {"label": "🔎 Job seeker / Chancenkarte", "ready": False},
    "study":     {"label": "🎓 Study / training", "ready": False},
    "schengen":  {"label": "✈️ Schengen short stay", "ready": False},
}


# ------------------------------------------------------------------ live rules + dropdown lists (cached)
_CACHE: dict = {}
_LOCK = threading.Lock()
CACHE_S = 12 * 3600


def _get(url: str):
    r = httpx.get(url, timeout=20, headers={"Accept": "application/json"})
    r.raise_for_status()
    return r.json()


def form_data(form: str) -> dict:
    """{'rules': {meta_key: {...}}, 'lists': {name: [(key, de, en)]}} for a form, cached 12 h.
    Raises on network errors (callers tell the user VIDEX is unreachable)."""
    with _LOCK:
        hit = _CACHE.get(form)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
    enum = FORMS[form]["enum"]
    rules = _get(f"{BASE}/api/visum-antrag/validation-metadata?visumAntragsartEnum={enum}")
    de = _get(f"{BASE}/api/visum-antrag/valuelists/?visumAntragsartEnum={enum}&language=de")
    en = _get(f"{BASE}/api/visum-antrag/valuelists/?visumAntragsartEnum={enum}&language=en")
    en_map = {x["valueListID"]["name"]: {i["key"]: i["value"] for i in x["valueListItems"]} for x in en}
    lists = {}
    for x in de:
        name = x["valueListID"]["name"]
        lists[name] = [(i["key"], i["value"], en_map.get(name, {}).get(i["key"]) or i["value"])
                       for i in x["valueListItems"]]
    data = {"rules": rules, "lists": lists}
    with _LOCK:
        _CACHE[form] = (time.time(), data)
    log.info("[videx] loaded rules (%d) and lists (%d) for %s", len(rules), len(lists), form)
    return data


# ------------------------------------------------------------------ questions
def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


class Q:
    """One question. kind: text | date | phone | email | country | list | yesno | count | fixed.
    fill: how the answer goes into the form: 't' text, 's' select, 'flag' checkbox, 'radio' (.ja/.nein),
    'kids'/'stays' (checkbox that opens a repeating block), None = not written (helper question)."""

    def __init__(self, key, label, kind, field=None, *, sec, opt=False, when: Optional[Callable] = None,
                 hint="", max=None, meta=None, lst=None, choices=None, prefill=None, fill=None,
                 date_rule=None, value=None, top=None):
        self.key, self.label, self.kind, self.field, self.sec = key, label, kind, field, sec
        self.opt, self.when, self.hint, self.max, self.meta = opt, when, hint, max, meta
        self.lst, self.choices, self.prefill, self.date_rule, self.value = lst, choices, prefill, date_rule, value
        self.top = top                                  # list kind: keys shown first
        self.fill = fill or {"text": "t", "date": "t", "phone": "t", "email": "t",
                             "country": "s", "list": "s", "fixed": None}.get(kind)

    def meta_key(self) -> str:
        return self.meta or re.sub(r"\[\d+\]", "", self.field or "")


YESNO = [("y", "Yes"), ("n", "No")]
MARRIED = ("verheiratet", "eingetr. Partnerschaft")
MAX_KIDS = 1                     # the web form only renders one child row (checked 2026-11-29)


def _split_name(p):
    parts = ((p or {}).get("full_name") or "").split()
    return parts


def _sug_surname(p, a):
    parts = _split_name(p)
    return [parts[-1]] if len(parts) >= 2 else []


def _sug_given(p, a):
    parts = _split_name(p)
    return [" ".join(parts[:-1])] if len(parts) >= 2 else []


def _same(key):
    return lambda p, a: [a[key]] if a.get(key) else []


def _const(*vals):
    return lambda p, a: list(vals)


def _person(prefix, field, sec, who, when=None, born=True, nat=True, residence=True, surname_sug=None):
    """Surname, first names, nationality, birth date/place, residence of a related person."""
    qs = [Q(f"{prefix}_surname", f"{who}: surname", "text", f"{field}.familienname", sec=sec, when=when,
            prefill=surname_sug),
          Q(f"{prefix}_given", f"{who}: first name(s)", "text", f"{field}.vorname", sec=sec, when=when)]
    if nat:
        qs.append(Q(f"{prefix}_nat", f"{who}: nationality", "country", f"{field}.staatsangehoerigkeitListe[0]",
                    sec=sec, when=when, prefill=_same("nat")))
    if born:
        qs += [Q(f"{prefix}_dob", f"{who}: date of birth", "date", f"{field}.geburtsdatum", sec=sec, when=when,
                 date_rule="past", hint="DD.MM.YYYY. Unknown day/month: 00.00.1960"),
               Q(f"{prefix}_pob", f"{who}: place of birth", "text", f"{field}.geburtsort", sec=sec, when=when)]
    if residence:
        qs.append(Q(f"{prefix}_res", f"{who}: city of residence", "text", f"{field}.wohnort", sec=sec, when=when))
    return qs


def _national_common() -> list:
    A = "antragsteller"
    P = f"{A}.personendaten"
    qs = [
        # ---- personal
        Q("surname", "Surname (as in passport)", "text", f"{A}.familienname", sec="Personal", prefill=_sug_surname),
        Q("birth_name", "Surname at birth / former surnames", "text", f"{A}.geburtsname", sec="Personal", opt=True,
          hint="Skip if never changed."),
        Q("given", "First name(s) (as in passport)", "text", f"{A}.vorname", sec="Personal", prefill=_sug_given),
        Q("dob", "Date of birth", "date", f"{A}.geburtsdatum", sec="Personal", date_rule="past", hint="DD.MM.YYYY"),
        Q("pob", "Place of birth", "text", f"{A}.geburtsort", sec="Personal"),
        Q("nat", "Current nationality", "country", f"{A}.staatsangehoerigkeitListe[0]", sec="Personal",
          hint="Type the country, e.g. Uzbekistan"),
        Q("cob", "Country of birth", "country", f"{A}.geburtsland", sec="Personal", prefill=_same("nat")),
        Q("nat_birth", "Former nationality (if different)", "country", f"{A}.staatsangehoerigkeitBeiGeburtListe[0]",
          sec="Personal", opt=True, hint="Skip if you always had the same nationality."),
        Q("sex", "Sex", "list", f"{A}.geschlecht", sec="Personal", lst="geschlecht"),
        Q("marital", "Marital status", "list", f"{A}.familienstand", sec="Personal", lst="familienstand"),
        Q("marital_since", "Marital status since", "date", f"{A}.familienstandUngleichLedigUndUnbekanntSeit",
          sec="Personal", when=lambda a: a.get("marital") not in (None, "", "ledig"),
          meta=f"{A}.familienstandUngleichLedigUndUnbekanntSeit.value", date_rule="past", hint="DD.MM.YYYY"),
    ]
    married = lambda a: a.get("marital") in MARRIED
    qs += [
        Q("sp_surname", "Spouse/partner: surname", "text", f"{P}.ehegatte.familienname", sec="Family", when=married),
        Q("sp_birth_name", "Spouse/partner: surname at birth", "text", f"{P}.ehegatte.geburtsname", sec="Family",
          when=married, opt=True),
        Q("sp_given", "Spouse/partner: first name(s)", "text", f"{P}.ehegatte.vorname", sec="Family", when=married),
        Q("sp_dob", "Spouse/partner: date of birth", "date", f"{P}.ehegatte.geburtsdatum", sec="Family",
          when=married, date_rule="past", hint="DD.MM.YYYY"),
        Q("sp_pob", "Spouse/partner: place of birth", "text", f"{P}.ehegatte.geburtsort", sec="Family", when=married),
        Q("sp_cob", "Spouse/partner: country of birth", "country", f"{P}.ehegatte.geburtsland", sec="Family",
          when=married, prefill=_same("nat")),
        Q("sp_nat", "Spouse/partner: nationality", "country", f"{P}.ehegatte.staatsangehoerigkeitListe[0]",
          sec="Family", when=married, prefill=_same("nat")),
        Q("sp_res", "Spouse/partner: city of residence", "text", f"{P}.ehegatte.wohnort", sec="Family", when=married),
        Q("kids", "How many children do you have? (also adult children and children who stay at home)", "count",
          f"{P}.kinder.vorhanden", sec="Family", choices=[("0", "0"), ("1", "1"), ("2", "2 or more")], fill="kids",
          hint="The VIDEX web form has a row for one child. With more children, the bot fills the first "
               "and you add the others by hand."),
    ]
    K = f"{P}.kinder.kindListe"
    for i in range(MAX_KIDS):
        w = (lambda i: lambda a: _int(a.get("kids")) > i)(i)
        c = f"Child {i + 1}"
        qs += [
            Q(f"kid{i}_surname", f"{c}: surname", "text", f"AntragKindNachname_{i}", sec="Family", when=w,
              meta=f"{K}.familienname", prefill=_same("surname")),
            Q(f"kid{i}_given", f"{c}: first name(s)", "text", f"AntragKindVorname_{i}", sec="Family", when=w,
              meta=f"{K}.vorname"),
            Q(f"kid{i}_sex", f"{c}: sex", "list", f"AntragKindGeschlecht_{i}", sec="Family", when=w,
              lst="geschlecht", meta=f"{K}.geschlecht"),
            Q(f"kid{i}_dob", f"{c}: date of birth", "date", f"AntragKindGebDatum_{i}", sec="Family", when=w,
              meta=f"{K}.geburtsdatum", date_rule="past", hint="DD.MM.YYYY"),
            Q(f"kid{i}_pob", f"{c}: place of birth", "text", f"AntragKindGebOrt_{i}", sec="Family", when=w,
              meta=f"{K}.geburtsort"),
            Q(f"kid{i}_res", f"{c}: city of residence", "text", f"AntragKindWohnort_{i}", sec="Family", when=w,
              meta=f"{K}.wohnort"),
            Q(f"kid{i}_nat", f"{c}: nationality", "country", f"AntragKindStaatsangehoerigkeit1_{i}", sec="Family",
              when=w, meta=f"{K}.staatsangehoerigkeitListe", prefill=_same("nat")),
        ]
    qs += _person("fa", f"{P}.eltern.vater", "Parents", "Father", surname_sug=_same("surname"))
    qs += _person("mo", f"{P}.eltern.mutter", "Parents", "Mother")
    qs += [
        Q("job_learned", "Learned profession (closest category)", "list", f"{P}.berufdaten.berufAuswahl",
          sec="Profession", lst="beruf", top=["17", "14", "20", "22", "13", "03", "18", "36", "99"]),
        Q("job_learned_more", "Learned profession: more details", "text", f"{P}.berufdaten.berufSonstiges",
          sec="Profession", opt=True, hint="e.g. SOFTWAREENTWICKLER"),
        Q("job_now", "Current job (if different)", "text", f"{P}.berufdaten.derzeitigeBeruflicheTaetigkeit",
          sec="Profession", opt=True),
        # ---- home address + contact
        Q("street", "Home address: street", "text", f"{P}.staendigeAnschrift.strasse", sec="Address"),
        Q("house", "Home address: house number", "text", f"{P}.staendigeAnschrift.hausnummer", sec="Address"),
        Q("addr_extra", "Home address: apartment / extra details", "text",
          f"{P}.staendigeAnschrift.sonstigeAdressangaben", sec="Address", opt=True),
        Q("zip", "Home address: postal code", "text", f"{P}.staendigeAnschrift.plz", sec="Address"),
        Q("city", "Home address: city", "text", f"{P}.staendigeAnschrift.ort", sec="Address",
          prefill=lambda p, a: [((p or {}).get("location") or "").split(",")[0]] if (p or {}).get("location") else []),
        Q("country", "Home address: country", "country", f"{P}.staendigeAnschrift.land", sec="Address",
          prefill=_same("nat")),
        Q("phone", "Phone number", "phone", f"{P}.staendigeAnschrift.kontaktdaten.telefon", sec="Address",
          prefill=lambda p, a: [(p or {}).get("phone")] if (p or {}).get("phone") else [],
          hint="With country code, e.g. +998 90 123 45 67"),
        Q("email", "Email", "email", f"{P}.staendigeAnschrift.kontaktdaten.email", sec="Address", opt=True,
          prefill=lambda p, a: [(p or {}).get("email")] if (p or {}).get("email") else []),
        Q("other_res", "Do you live in a country other than your nationality?", "yesno",
          f"{A}.aufenthaltsberechtigung", sec="Address", choices=YESNO, fill="flag"),
        Q("res_permit_type", "Residence permit there: type", "text",
          f"{A}.aufenthaltsberechtigung.artDerRueckkehrberechtigung", sec="Address",
          when=lambda a: a.get("other_res") == "y"),
        Q("res_permit_no", "Residence permit there: number", "text",
          f"{A}.aufenthaltsberechtigung.rueckkehrDokumentNr", sec="Address", when=lambda a: a.get("other_res") == "y"),
        Q("res_permit_until", "Residence permit there: valid until", "date",
          f"{A}.aufenthaltsberechtigung.rueckkehrGueltigBis", sec="Address", when=lambda a: a.get("other_res") == "y",
          date_rule="future", hint="DD.MM.YYYY"),
        # ---- passport
        Q("pass_type", "Travel document type", "list", f"{A}.pass.passArt", sec="Passport", lst="pass_art",
          top=["01", "05", "04", "99"]),
        Q("pass_no", "Passport number", "text", f"{A}.pass.passnummer", sec="Passport",
          hint="Letters and digits as printed, e.g. FA1234567"),
        Q("pass_from", "Passport issue date", "date", f"{A}.pass.gueltigVon", sec="Passport", date_rule="past",
          hint="DD.MM.YYYY"),
        Q("pass_until", "Passport valid until", "date", f"{A}.pass.gueltigBis", sec="Passport", date_rule="future",
          hint="DD.MM.YYYY"),
        Q("pass_state", "Issuing country", "country", f"{A}.pass.ausstellenderStaat", sec="Passport",
          prefill=_same("nat")),
        Q("pass_by", "Issued by (authority)", "text", f"{A}.pass.ausgestelltVon", sec="Passport",
          hint="As printed in the passport, e.g. MIA 12345"),
    ]
    return qs


# Answers are one dict per profile, shared by all visa types. Personal, passport, earlier-stay and declaration
# answers are shared; trip dates, the reference (employer / school), funding and the German address differ per
# visa, so the language course uses its own keys (prefix "lc_"). Skilled worker keeps its original keys.
_LONG = {
    "skilled": dict(p="", purpose="Erwerbstätigkeit", sec="Employer", who="Employer", org="Employer in Germany",
                    field=None, funds="EIGENES GEHALT AUS ARBEITSVERTRAG",
                    until_hint="Contract end as DD.MM.YYYY, or short text, max 10 characters, e.g. UNBEFR."),
    "language": dict(p="lc_", purpose="Sprachkurs", sec="Language school", who="School",
                     org="Language school in Germany", field="10", funds="SPERRKONTO",
                     until_hint="Course end as DD.MM.YYYY (max 10 characters)"),
}


def _long_stay(visa: str) -> list:
    v = _LONG[visa]
    k = v["p"]
    sec, who = v["sec"], v["who"]
    qs = _national_common()
    R = "reisedaten"
    qs.append(Q("_purpose", "Purpose of stay", "fixed", f"{R}.dvisumAufenthaltszweck", sec="Trip",
                value=v["purpose"], fill="s"))
    if visa == "skilled":
        qs.append(Q("job_de", "Job you will do in Germany", "text", f"{R}.dvisumErwerbstaetigkeit", sec="Trip",
                    prefill=lambda p, a: [((p or {}).get("job_titles") or [""])[0]] if (p or {}).get("job_titles") else [],
                    hint="As in your employment contract, e.g. SOFTWAREENTWICKLER"))
    qs += [
        Q(f"{k}arrival", "Planned entry date", "date", "visumdaten.gueltigkeit.von", sec="Trip", date_rule="future",
          hint="DD.MM.YYYY" + (" (shortly before the course starts)" if k else "")),
        Q(f"{k}until", "Planned stay until (approx.)", "text", "visumdaten.gueltigkeit.bisUngefaehr", sec="Trip", max=10,
          meta="visumdaten.gueltigkeit.bisUngefaehr.value", hint=v["until_hint"]),
        Q("stays", "How many earlier stays in Germany? (up to 3 newest)", "count", "fruehereReisen.aufenthalteVorhanden",
          sec="Trip", choices=[(str(i), str(i)) for i in range(4)], fill="stays"),
    ]
    for i in range(3):
        w = (lambda i: lambda a: _int(a.get("stays")) > i)(i)
        F = f"fruehereReisen.aufenthaltListe[{i}]"
        qs += [Q(f"stay{i}_from", f"Earlier stay {i + 1}: from", "date", f"{F}.von", sec="Trip", when=w,
                 date_rule="past", hint="DD.MM.YYYY"),
               Q(f"stay{i}_to", f"Earlier stay {i + 1}: until", "date", f"{F}.bis", sec="Trip", when=w,
                 date_rule="past", hint="DD.MM.YYYY"),
               Q(f"stay{i}_where", f"Earlier stay {i + 1}: where (city)", "text", f"{F}.ort", sec="Trip", when=w)]
    O, C = "referenz.organisation", "referenz.ansprechpartner"
    reg = f"{k}org_reg"
    qs += [
        Q("_ref", "Reference type", "fixed", "referenz.referenzArt", sec=sec, value="3", fill="s"),
        Q(f"{k}org_name", f"{v['org']}: name", "text", f"{O}.name", sec=sec),
        Q(f"{k}org_city", f"{who}: city", "text", f"{O}.sitz", sec=sec),
        Q(f"{k}org_country", f"{who}: country", "country", f"{O}.land", sec=sec, prefill=_const("DEU")),
        Q(f"{k}org_field", f"{who}: field of activity", "list", f"{O}.wirkungsbereich", sec=sec,
          lst="organisation_wirkungsbereich", prefill=_const(v["field"]) if v["field"] else None),
        Q(reg, f"{who}: register type", "list", f"{O}.registerName", sec=sec,
          lst="organisation_register", opt=True, hint="Usually Handelsregister for a GmbH. Skip if unknown."),
        Q(f"{k}org_reg_city", f"{who}: register court city", "text", f"{O}.registerOrt", sec=sec, opt=True,
          when=lambda a: bool(a.get(reg))),
        Q(f"{k}org_reg_no", f"{who}: register number", "text", f"{O}.registerNummer", sec=sec, opt=True,
          when=lambda a: bool(a.get(reg)), hint="e.g. HRB 123456"),
        Q(f"{k}ct_surname", f"{who} contact person: surname", "text", f"{C}.familienname", sec=sec),
        Q(f"{k}ct_given", f"{who} contact person: first name(s)", "text", f"{C}.vorname", sec=sec),
        Q(f"{k}ct_street", f"{who} address: street", "text", f"{C}.anschrift.strasse", sec=sec),
        Q(f"{k}ct_house", f"{who} address: house number", "text", f"{C}.anschrift.hausnummer", sec=sec),
        Q(f"{k}ct_zip", f"{who} address: postal code", "text", f"{C}.anschrift.plz", sec=sec),
        Q(f"{k}ct_city", f"{who} address: city", "text", f"{C}.anschrift.ort", sec=sec,
          prefill=_same(f"{k}org_city")),
        Q(f"{k}ct_country", f"{who} address: country", "country", f"{C}.anschrift.land", sec=sec,
          prefill=_const("DEU")),
        Q(f"{k}ct_phone", f"{who} contact: phone", "phone", f"{C}.kontaktdaten.telefon", sec=sec,
          hint="e.g. +49 30 1234567"),
        Q(f"{k}ct_email", f"{who} contact: email", "email", f"{C}.kontaktdaten.email", sec=sec, opt=True),
        # ---- funding + stay
        Q(f"{k}funds", "How will you pay your living costs in Germany?", "text", f"{R}.lebensunterhalt.sonstigesText",
          sec="Stay", prefill=_const(v["funds"]),
          hint="Blocked account: SPERRKONTO" if k else None),
        Q("_obligation", "Formal declaration of commitment", "fixed", "referenz.foermlicheVerpflichtungserklaerung",
          sec="Stay", value="n", fill="radio"),
        Q(f"{k}de_street", "Address in Germany: street (if known)", "text", "zusatzangaben.aufenthaltStrasse",
          sec="Stay", opt=True),
        Q(f"{k}de_house", "Address in Germany: house number (if known)", "text", "zusatzangaben.aufenthaltHausnummer",
          sec="Stay", opt=True, when=lambda a: bool(a.get(f"{k}de_street"))),
        Q(f"{k}de_zip", "Address in Germany: postal code (5 digits)", "text", "zusatzangaben.aufenthaltPlz", sec="Stay",
          prefill=_same(f"{k}ct_zip")),
        Q(f"{k}de_city", "Address in Germany: city", "text", "zusatzangaben.aufenthaltOrt", sec="Stay",
          prefill=_same(f"{k}ct_city")),
        Q("keep_home", "Will you keep a home outside Germany?", "yesno", "antragsteller.personendaten.wohnortImAusland",
          sec="Stay", choices=YESNO, fill="flag"),
        Q("keep_home_where", "Where is that home?", "text", "antragsteller.personendaten.wohnortImAuslandOrt",
          sec="Stay", when=lambda a: a.get("keep_home") == "y"),
        Q("family_join", "Will family members come with you?", "yesno",
          "antragsteller.personendaten.mitreisendeFamilienangehoerige", sec="Stay", choices=YESNO, fill="flag"),
        Q("family_who", "Which family members?", "text",
          "antragsteller.personendaten.mitreisendeFamilienangehoerigeText", sec="Stay",
          when=lambda a: a.get("family_join") == "y"),
        Q("insured", "Do you have health insurance for the stay in Germany?", "yesno",
          "antragsteller.personendaten.krankenversicherung", sec="Stay", choices=YESNO, fill="flag"),
        # ---- declarations
        Q("crim", "Have you ever been convicted of a crime (in Germany or abroad)?", "yesno", "erklaerung.vorbestraft",
          sec="Declarations", choices=YESNO, fill="radio"),
        Q("crim_when", "Conviction abroad: when and where?", "text", "erklaerung.strafeImAusland.wannUndWo",
          sec="Declarations", when=lambda a: a.get("crim") == "y"),
        Q("crim_why", "Conviction abroad: reason", "text", "erklaerung.strafeImAusland.grund", sec="Declarations",
          when=lambda a: a.get("crim") == "y"),
        Q("crim_what", "Conviction abroad: type and amount of the sentence", "text",
          "erklaerung.strafeImAusland.artUndHoeheDerStrafe", sec="Declarations", when=lambda a: a.get("crim") == "y"),
        Q("crim_de", "Conviction in Germany: when, where, reason, sentence", "text",
          "erklaerung.strafeInDeutschland.wannUndWo", sec="Declarations", opt=True,
          when=lambda a: a.get("crim") == "y", hint="Skip if the conviction was not in Germany."),
        Q("expelled", "Have you ever been expelled or deported, or refused entry to Germany or the Schengen area?",
          "yesno", "erklaerung.ausgewiesen", sec="Declarations", choices=YESNO, fill="radio"),
        Q("expelled_info", "Details", "text", "erklaerung.ausgewiesenAngaben", sec="Declarations",
          when=lambda a: a.get("expelled") == "y"),
        Q("disease", "Do you have a disease that endangers public health (as asked on the official form)?", "yesno",
          "erklaerung.krankheiten", sec="Declarations", choices=YESNO, fill="radio"),
        Q("disease_info", "Details", "text", "erklaerung.krankheitenAngaben", sec="Declarations",
          when=lambda a: a.get("disease") == "y"),
    ]
    return qs


_QS = {"skilled": _long_stay("skilled"), "language": _long_stay("language")}


def questions(visa: str) -> list:
    return _QS[visa]


def form_of(visa: str) -> str:
    return VISA_TYPES[visa]["form"]


def applicable(visa: str, a: dict) -> list:
    return [q for q in questions(visa) if q.kind != "fixed" and (q.when is None or q.when(a))]


def next_question(visa: str, a: dict) -> Optional[Q]:
    for q in applicable(visa, a):
        if q.key not in a:
            return q
    return None


def progress(visa: str, a: dict) -> tuple:
    qs = applicable(visa, a)
    return sum(1 for q in qs if q.key in a), len(qs)


def index_of(visa: str, key: str) -> int:
    return next(i for i, q in enumerate(questions(visa)) if q.key == key)


# ------------------------------------------------------------------ cleanup + validation
_CYR = dict(zip("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯЎҚҒҲӘӨҮҰІҢҺ",
                ["A", "B", "V", "G", "D", "E", "YO", "ZH", "Z", "I", "Y", "K", "L", "M", "N", "O", "P", "R", "S", "T",
                 "U", "F", "KH", "TS", "CH", "SH", "SHCH", "", "Y", "", "E", "YU", "YA", "O", "Q", "G", "H", "A", "O",
                 "U", "U", "I", "N", "H"]))
_APOS = str.maketrans({"ʻ": "'", "ʼ": "'", "‘": "'", "’": "'", "`": "'", "´": "'"})


def to_form_text(s: str) -> str:
    """UPPERCASE Latin as VIDEX requires: Cyrillic transliterated, accents dropped, ÄÖÜ kept."""
    s = " ".join((s or "").translate(_APOS).split()).upper()
    out = []
    for ch in s:
        if ch in "ÄÖÜ":
            out.append(ch)
        elif ch in _CYR:
            out.append(_CYR[ch])
        else:
            out.append("".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c)))
    return "".join(out)


DATE_RE = re.compile(r"^\s*(\d{1,2})[./\-\s](\d{1,2})[./\-\s](\d{4})\s*$")
ISO_RE = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*$")


def to_date(s: str) -> Optional[str]:
    m = DATE_RE.match(s or "")
    if m:
        d, mo, y = m.groups()
    else:
        m = ISO_RE.match(s or "")
        if not m:
            return None
        y, mo, d = m.groups()
    return f"{int(d):02d}.{int(mo):02d}.{y}"


def to_phone(s: str) -> str:
    s = re.sub(r"[^\d+ ()/-]", "", (s or "").strip())
    return ("00" + s[1:].lstrip()) if s.startswith("+") else s


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def _rule(rules: dict, q: Q) -> dict:
    k = q.meta_key()
    return rules.get(k) or rules.get(k + ".value") or {}


def check(q: Q, raw: str, rules: dict) -> tuple:
    """(True, clean value) or (False, error message for the user). For text-like kinds only."""
    raw = (raw or "").strip()
    if not raw:
        return False, "Please send a value."
    if q.kind == "email":
        v = raw.lower()
        if not EMAIL_RE.match(v):
            return False, "That doesn't look like an email address."
    elif q.kind == "phone":
        v = to_phone(raw)
        if not re.search(r"\d{6,}", v.replace(" ", "")):
            return False, "Please send the full number with country code, e.g. +998 90 123 45 67."
    elif q.kind == "date":
        v = to_date(raw)
        if not v:
            return False, "Please use DD.MM.YYYY, e.g. 01.02.1990."
        try:
            d = datetime.strptime(v, "%d.%m.%Y").date()
        except ValueError:
            d = None                                     # 00.00.YYYY style (unknown day): the form's rule decides
        if d and q.date_rule == "past" and d > date.today():
            return False, "This date must be in the past."
        if d and q.date_rule == "future" and d < date.today():
            return False, "This date must be in the future."
    else:
        v = to_form_text(raw)
    r = _rule(rules, q)
    limit = min(x for x in (q.max, r.get("maxLength"), 10 ** 6) if x)
    if len(v) > limit:
        return False, f"Too long: max {limit} characters (yours: {len(v)})."
    rx = r.get("maskRegex")
    if rx and q.kind != "email":
        try:
            ok = re.match(rx, v) is not None
        except re.error:
            ok = True
        if not ok:
            if q.kind == "date":
                return False, "VIDEX does not accept this date. Use DD.MM.YYYY."
            return False, ("VIDEX does not accept some characters here. Use Latin letters, digits and "
                           "- . , / ' only." + (f"\nCleaned up it reads: {v}" if v else ""))
    return True, v


# ------------------------------------------------------------------ countries + lists
_ALIASES = {"UZBEKISTAN": "UZB", "OZBEKISTON": "UZB", "O'ZBEKISTON": "UZB", "УЗБЕКИСТАН": "UZB",
            "KAZAKHSTAN": "KAZ", "QAZAQSTAN": "KAZ", "КАЗАХСТАН": "KAZ", "GERMANY": "DEU", "DEUTSCHLAND": "DEU",
            "ГЕРМАНИЯ": "DEU", "RUSSIA": "RUS", "РОССИЯ": "RUS", "USA": "USA", "UK": "GBR", "ENGLAND": "GBR",
            "KYRGYZSTAN": "KGZ", "TAJIKISTAN": "TJK", "TURKMENISTAN": "TKM", "TURKEY": "TUR", "TÜRKIYE": "TUR"}


def _norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", (s or "").upper()) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9А-ЯЁ']+", " ", s).strip()


def match_country(raw: str, lists: dict) -> list:
    """Candidate keys for typed text: one exact hit, or up to 4 close ones."""
    items = lists.get("land") or []
    by_key = {k: (de, en) for k, de, en in items}
    t = _norm(raw)
    if not t:
        return []
    if t in _ALIASES and _ALIASES[t] in by_key:
        return [_ALIASES[t]]
    if t.upper() in by_key:
        return [t.upper()]
    names = {}
    for k, de, en in items:
        for n in (de, en):
            names.setdefault(_norm(n), k)
    if t in names:
        return [names[t]]
    hits = [names[n] for n in difflib.get_close_matches(t, list(names), n=6, cutoff=0.6)]
    hits += [k for n, k in names.items() if t in n and len(t) >= 4]
    out = []
    for k in hits:
        if k not in out:
            out.append(k)
    return out[:4]


def list_items(q: Q, lists: dict) -> list:
    """[(key, English label)] for a list question; q.top keys first."""
    if q.choices:
        return list(q.choices)
    items = [(k, en) for k, de, en in lists.get(q.lst) or []]
    if q.top:
        first = [i for k in q.top for i in items if i[0] == k]
        items = first + [i for i in items if i not in first]
    return items


def label_of(q: Q, value, lists: dict) -> str:
    """Human-readable answer."""
    if value in (None, ""):
        return "—"
    if q.kind == "country":
        for k, de, en in lists.get("land") or []:
            if k == value:
                return en
    if q.kind in ("list", "yesno", "count"):
        for k, lab in list_items(q, lists):
            if k == value:
                return lab
    return str(value)


# ------------------------------------------------------------------ answers -> form actions
def actions(visa: str, a: dict) -> list:
    """Ordered [(op, field_id, value)] for the filler. op: t=text, s=select key, on/off=checkbox, r=radio."""
    out = []
    for q in questions(visa):
        if q.kind != "fixed" and (q.when is not None and not q.when(a)):
            continue
        v = q.value if q.kind == "fixed" else a.get(q.key)
        if q.fill in ("kids", "stays"):
            if _int(v) > 0:
                out.append(("on", q.field, ""))
            continue
        if v in (None, ""):
            continue
        if q.fill == "flag":
            out.append(("on" if v == "y" else "off", q.field, ""))
        elif q.fill == "radio":
            out.append(("r", f"{q.field}.{'ja' if v == 'y' else 'nein'}", ""))
        elif q.fill in ("t", "s"):
            out.append((q.fill, q.field, v))
    return out


def summary_rows(visa: str, a: dict, lists: dict) -> list:
    """[(section, label, shown value, key)] for the review and the answer sheet."""
    return [(q.sec, q.label, label_of(q, a.get(q.key), lists), q.key) for q in applicable(visa, a)]


# ------------------------------------------------------------------ AI auto-fill (draft answers from text + photos)
# Declarations are legal statements by the applicant: never taken from the AI, always asked with buttons.
NEVER_AI = {"crim", "crim_when", "crim_why", "crim_what", "crim_de", "expelled", "expelled_info", "disease",
            "disease_info"}

AI_PROMPT = """You extract answers for the official German national visa application form (VIDEX) from what the
applicant sent: free notes in any language (Russian, Uzbek, English, German) and photos or scans (passport data page,
ID card, school enrolment letter, accommodation, and similar).
Return ONLY JSON: {"answers": {"<key>": "<value>"}, "unsure": ["<key>", ...]}

Rules:
- Use only facts that are in the input. Never guess, never invent, never fill a field from general knowledge.
  Leave a key out when the input does not give it.
- Dates: DD.MM.YYYY.
- The applicant's names: exactly the Latin spelling printed in the passport (use the MRZ lines if readable).
  Other names, places and addresses: Latin letters; transliterate Cyrillic.
- Passport number, birth date, expiry date, sex and nationality: prefer the passport MRZ when it is readable.
- type "country": ISO 3166-1 alpha-3 code, e.g. UZB, KAZ, DEU, RUS.
- types "list", "yesno", "count": exactly one of the option keys shown for that field (yes = y, no = n).
- type "phone": with the country code, e.g. +998 90 123 45 67.
- An OPTIONAL field may be "" only when the input clearly says there is nothing (e.g. no other birth name).
- "unsure": keys whose source was hard to read, ambiguous or contradictory.
Today is {today}.

Fields (key | type | question | hint | options):
{fields}"""


def ai_prompt(visa: str, lists: dict) -> str:
    lines = []
    for q in questions(visa):
        if q.kind == "fixed" or q.key in NEVER_AI:
            continue
        row = f"{q.key} | {q.kind}{' (optional)' if q.opt else ''} | {q.label} | {q.hint or ''}"
        if q.kind in ("list", "yesno", "count"):
            row += " | " + "; ".join(f"{k}={lab}" for k, lab in list_items(q, lists))
        lines.append(row)
    return AI_PROMPT.replace("{today}", date.today().strftime("%d.%m.%Y")).replace("{fields}", "\n".join(lines))


def ai_accept(visa: str, raw: dict, rules: dict, lists: dict) -> tuple:
    """Validate AI answers with the same rules as typed answers.
    Returns (clean {key: value}, bad {key: (raw value, reason)}). Unknown keys and declarations are dropped."""
    clean, bad = {}, {}
    for q in questions(visa):
        if q.kind == "fixed" or q.key in NEVER_AI or q.key not in (raw or {}):
            continue
        v = raw[q.key]
        if v is None or isinstance(v, (dict, list)):
            continue
        v = str(v).strip()
        if v == "":
            if q.opt:
                clean[q.key] = ""
            continue
        if q.kind in ("list", "yesno", "count"):
            items = list_items(q, lists)
            if v not in {k for k, _ in items}:
                hit = [k for k, lab in items if lab.lower() == v.lower()]
                if len(hit) != 1:
                    bad[q.key] = (v, "not one of the options")
                    continue
                v = hit[0]
            clean[q.key] = v
        elif q.kind == "country":
            hits = match_country(v, lists)
            if len(hits) == 1:
                clean[q.key] = hits[0]
            else:
                bad[q.key] = (v, "country not recognised")
        else:
            ok, out = check(q, v, rules)
            if ok:
                clean[q.key] = out
            else:
                bad[q.key] = (v, out)
    return clean, bad
