#!/usr/bin/env python3
"""Reported and legal restrictions, one record per phase. Edit here, then run to write docs/data/events.json."""
import json
from pathlib import Path

GULF = ["BHR", "KWT", "OMN", "QAT", "SAU", "ARE"]
READ, NOT = "2026-12-22", None  # date the page was last read, or None if it could not be opened
S = {
 "afp": ["AFP via Al-Monitor, 6 Mar 2026", "https://www.al-monitor.com/originals/2026/03/leading-satellite-firm-hold-back-gulf-state-images", READ],
 "wapo": ["Washington Post via Spokesman-Review, 12 Mar 2026", "https://www.spokesman.com/stories/2026/mar/12/satellite-companies-restrict-access-to-middle-east/", READ],
 "reuters": ["Reuters via Al-Monitor, 4 Apr 2026", "https://www.al-monitor.com/originals/2026/04/satellite-firm-planet-labs-indefinitely-withhold-iran-war-images", READ],
 "bbg": ["Bloomberg graphic, Apr 2026", "https://www.bloomberg.com/graphics/2026-satellite-imagery-restrictions-iran/", NOT],
 "mee": ["Middle East Eye, 28 Aug 2026", "https://www.middleeasteye.net/news/us-satellite-imagery-restrictions-leave-journalists-dark-iran-and-gaza", READ],
 "satnews": ["SatNews, 5 Jul 2026", "https://satnews.com/2026/07/05/breaking-orbital-silence-planet-labs-restores-strategic-middle-east-imagery-pipelines/", READ],
 "sfgate": ["SFGATE, Jul 2026", "https://www.sfgate.com/tech/article/sf-planet-labs-22364242.php", NOT],
 "mil": ["Militarnyi, 29 Nov 2026", "https://militarnyi.com/en/news/u-s-pressures-satellite-companies-to-restrict-access-to-middle-east-imagery/", READ],
 "semafor": ["Semafor, 5 Nov 2023", "https://www.semafor.com/article/11/05/2023/satellite-companies-are-restricting-gaza-images", READ],
 "f24": ["AFP via France 24, 10 Mar 2026", "https://www.france24.com/en/live-news/20260310-us-satellite-firm-extends-middle-east-image-delay", NOT],
 "eu": ["Council Decision (CFSP) 2026/1716, third-party copy", "https://lawplayer.com/eu/act/32026D1716", READ],
 "bcat": ["Bellingcat, 29 Oct 2026", "https://www.bellingcat.com/news/2026/10/29/eu-satellite-imagery-delayed-over-gaza-and-parts-of-west-bank-by-24-hours/", READ],
 "sj": ["Secjuice tile sweep, Nov 2026", "https://secjuice.com/europes-next-day-satellite-zone-covers-tel-aviv-not-jerusalem/", NOT],
 "pl": ["Planet Data API image counts, measured for this map", "https://docs.planet.com/develop/apis/data/", READ],
 "cdse": ["Copernicus catalogue, measured for this map", "https://catalogue.dataspace.copernicus.eu/odata/v1/Products", READ],
 "fr": ["Federal Register 2020-15770, 21 Jul 2020", "https://www.federalregister.gov/documents/2020/07/21/2020-15770/notice-of-findings-regarding-commercial-availability-of-non-us-satellite-imagery-with-respect-to", NOT],
 "cfr": ["15 CFR part 960", "https://www.ecfr.gov/current/title-15/subtitle-B/chapter-IX/subchapter-D/part-960", NOT],
 "agha": ["Zena Agha, via The Business Standard", "https://www.tbsnews.net/analysis/israel-cant-hide-evidence-its-occupation-anymore-116344", NOT],
}
GCC = "“Gulf States” is drawn here as Bahrain, Kuwait, Oman, Qatar, Saudi Arabia and the UAE; that reading is ours. The measured gap is narrower: most of Saudi Arabia and Oman is in the catalogue, while the Gulf's open water is not."
EV = []


def ev(id, lane, provider, control, title, start, end, end_status, areas, conf, basis, sources, note, sensor="optical",
       applies="new collection", evidence=None, disputed=False, reason="", status_note=""):
    EV.append(dict(id=id, lane=lane, provider=provider, sensor=sensor, control_type=control, title=title, start=start, end=end,
                   end_status=end_status, last_evidence=evidence, areas=areas, geometry_confidence=conf, legal_basis=basis,
                   applies_to=applies, stated_reason=reason, disputed=disputed, status_note=status_note, note=note,
                   sources=[dict(label=S[s][0], url=S[s][1], read=S[s][2]) for s in sources]))


WAR = "Protect allied and civilian personnel; keep imagery from being used for targeting"
ev("planet-gaza-2023", "Planet: Gaza, Israel, Lebanon", "Planet", "time_delay", "Gaza imagery delayed or missing", "2023-10-22", None, "unknown",
   ["GAZA"], "named_area", "company_policy", ["semafor", "afp"],
   "High-resolution imagery reported unavailable since 22 Oct 2023, and lower-resolution imagery for 30 Oct to 1 Nov. Planet called this standard protocol. AFP later reported a 30-day delay for Gaza without giving its dates.",
   evidence="2023-11-05")
ev("planet-mar6-gulf", "Planet: Gulf states, Iraq", "Planet", "time_delay", "96-hour delay", "2026-03-06", "2026-03-10", "known", GULF + ["IRQ"],
   "named_area", "company_policy", ["afp", "wapo"], "Iran was explicitly excluded. The notice also named undefined “adjacent conflict zones”, not drawn. AFP does not list Iraq by name; the Washington Post does. " + GCC, reason=WAR)
for k, lane, areas in (("gulf", "Planet: Gulf states, Iraq", GULF + ["IRQ"]), ("iran", "Planet: Iran", ["IRN"])):
    ev(f"planet-mar10-{k}", lane, "Planet", "time_delay", "14-day delay", "2026-03-10", "2026-04-04", "known", areas, "named_area", "company_policy",
       ["wapo", "f24", "reuters"], "Extended to all of Iran and “nearby allied bases” (bases not listed). Reports date the change between 9 and 11 March; 10 March is used. Planet said then that no government had ordered it. " + (GCC if k == "gulf" else ""), reason=WAR)
ev("planet-apr-gulf", "Planet: Gulf states, Iraq", "Planet", "withheld", "Withheld, case by case. Still missing in the areas measured", "2026-04-04", None, "ongoing_as_of", GULF + ["IRQ"],
   "named_area", "voluntary_request", ["reuters", "bbg", "mee", "satnews", "mil", "pl"],
   "Back-dated to imagery from 9 March, after a US government request. Reports conflicted after 1 July: SatNews described a rollback across the Middle East; Middle East Eye reported on 28 August that most of the Gulf suspension remained. Planet's catalogue on 22 December supports the second: images are still missing over all of Kuwait, Bahrain and Qatar, half of the UAE, a third of Iraq, a quarter of Oman and 8% of Saudi Arabia. " + GCC,
   evidence="2026-12-22", applies="new collection and archive from 9 Mar 2026", reason=WAR)
ev("planet-apr-iran", "Planet: Iran", "Planet", "withheld", "Withheld indefinitely, case by case", "2026-04-04", "2026-07-01", "known", ["IRN"], "named_area", "voluntary_request",
   ["reuters", "bbg", "mee"], "Back-dated to imagery from 9 March. Partly lifted on 1 July, “particularly over Iran” (Middle East Eye). Not everything was released.", applies="new collection and archive from 9 Mar 2026", reason=WAR)
ev("planet-apr-levant", "Planet: Gaza, Israel, Lebanon", "Planet", "withheld", "Withheld, case by case. Still missing", "2026-04-04", None, "ongoing_as_of", ["ISRAEL_CAP", "LBN", "GAZA"],
   "named_area", "voluntary_request", ["reuters", "bbg", "mil", "pl"], "Israel and Lebanon come from Bloomberg’s list, which could not be re-read for this map. Militarnyi, citing a New York Times opinion piece, also names Gaza and southern Lebanon. In Planet's catalogue on 22 December, images were still missing over all of Israel, Gaza and Lebanon.",
   evidence="2026-12-22", applies="new collection and archive from 9 Mar 2026", reason=WAR)
ev("planet-jul-delay", "Planet: Iran", "Planet", "time_delay", "Delay reinstated, length not found", "2026-07-10", None, "unknown", ["IRN", "PAK", "AFG", "TKM", "UZB", "AZE"],
   "named_area", "company_policy", ["sfgate", "mil", "pl"], "Also Pakistan, Afghanistan, Turkmenistan, Uzbekistan and Azerbaijan. Rests on excerpts of one article that could not be opened. Treat as a lead. Checked at ten places in these six countries in July, September and December: new images were listed a median of 2 to 4 hours after capture, like a control area. That covers when images are listed. Whether downloads were held back could not be tested.", evidence="2026-07-10",
   status_note="Delay reported in July. None seen in when images are listed")
ev("planet-measured", "Planet: measured gap in catalogue", "Planet", "withheld", "Images still missing from the catalogue", "2026-03-09", None, "ongoing_as_of", [],
   "measured", "voluntary_request", ["pl", "reuters", "mee"],
   "Regular coverage stops after 8 March 2026 across most of the affected cells, matching the reported cut-off, and was still missing on 22 December. It covers 99% of the open water of the Persian Gulf, Kuwait, Bahrain, Qatar, the Strait of Hormuz, the Levant, and parts of Iraq, the UAE and the Red Sea, plus separate patches in Saudi Arabia and Oman. Iran is almost entirely back. Seen from one account. The counts show that images are absent, not why.",
   evidence="2026-12-22", applies="new collection and archive from 9 Mar 2026", reason=WAR)
ev("vantor", "Vantor: “parts of the Middle East”", "Vantor (formerly Maxar)", "customer_control", "Limits on who may task or buy", "2026-03-10", None, "unknown", [],
   "named_area", "company_policy", ["wapo", "reuters", "f24", "mil"], "NOT DRAWN: Vantor has only said “parts of the Middle East”, so any outline would be invented. It can limit who tasks new images or buys archive. It says this is its own policy. Start is approximate (reported 10 to 12 March).",
   evidence="2026-11-29", applies="new collection and archive", reason="Company policy on areas where allied forces operate")
EU = dict(sensor="Sentinel-1 radar and Sentinel-2 optical")
ev("eu-emed", "EU Sentinel: Eastern Mediterranean", "EU Copernicus", "time_delay", "24-hour delay, never announced", "2026-03-28", None, "ongoing_as_of", [], "measured", "council_decision",
   ["cdse", "bcat", "sj"], "Drawn from measured tiles. Still held in December, except that between 15 and 18 November 2026 the Sentinel-2 hold was dropped on three tiles: 36RXV (Gaza), 36SXA (Tel Aviv) and 36SXB (Haifa). No announcement of that change was found. An EU spokesperson said the delay was not related to events in Gaza.", evidence="2026-12-22", reason="Mitigate possible threats arising from the regional war", **EU)
ev("eu-redsea", "EU Sentinel: Red Sea, Gulf of Aden", "EU Copernicus", "time_delay", "24-hour delay", "2025-03-29", None, "ongoing_as_of", [], "measured", "council_decision",
   ["cdse", "bcat", "sj"], "Drawn from measured tiles. In the measurements it begins on 29 March 2025 over the Red Sea and a small part of the Gulf of Aden, then spreads across the Gulf of Aden and western Arabian Sea around 25 April 2025. Bellingcat reports researchers noticed it in March and April 2025, after US strikes in Yemen.", evidence="2026-12-22", sensor="Sentinel-2 optical")
ev("eu-oman", "EU Sentinel: Gulf of Oman", "EU Copernicus", "time_delay", "24-hour delay by Council Decision", "2026-07-15", None, "ongoing_as_of", ["EU_OMAN"], "published", "council_decision",
   ["eu", "bcat", "cdse"], "The outline is the decision’s own annex. It covers the outer Gulf of Oman, NOT the Strait of Hormuz or the Persian Gulf, despite some press reports. Measured Sentinel-2 tiles extend beyond it. The decision also names Sentinel-1, but no held Sentinel-1 image was found inside the outline; radar passes cover only its western part. Bellingcat reports that a corrigendum of 29 July withdrew the published decision while the delay continued.", evidence="2026-12-22", reason="Adopted after a US request", **EU)
ev("israel-cap", "Israel: resolution cap (US law)", "All US licensees", "resolution_cap", "No finer than 0.4 m", "2020-07-21", None, "ongoing_as_of", ["ISRAEL_CAP"], "legal_text", "statute",
   ["fr", "cfr"], "Kyl-Bingaman Amendment, Public Law 104-201 s.1064. Was 2 m before July 2020. It limits detail, not access, and does not bind non-US companies. The rule says “Israel” without defining its edge.", evidence="2026-12-22", applies="new collection and archive", reason="US law: no finer than imagery readily available from non-US sellers")
ev("israel-cap-occupied", "Israel: resolution cap (US law)", "All US licensees", "resolution_cap", "Cap applied in practice (reported)", "2020-07-21", None, "ongoing_as_of", ["OCCUPIED"], "named_area", "company_policy",
   ["agha"], "Researchers report the cap also being applied to the West Bank, East Jerusalem, Gaza and the Golan. No official text doing so was found.", evidence="2026-12-22", applies="new collection and archive")

out = Path(__file__).resolve().parent.parent / "docs/data/events.json"
out.write_text(json.dumps({"checked": READ, "events": EV}, ensure_ascii=False, indent=1))
print(len(EV), "events")
