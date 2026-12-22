# QUESTIONS.md — Open Confirmations & Unverified Rules

Every unconfirmed astrological rule or missing reference detail is tracked here.
In the app UI/report, unconfirmed items must display: **नियम निश्चित नाही / Rule not confirmed**.

## 1. Missing Reference Pages
- [ ] **Page 1 (Cover & birth details):** Not present in `reference/`. Needed to confirm layout/wording and the exact printed birth place, date, and time for the acceptance chart.
- [ ] **Page 6 (विंशोत्तरी महादशा / अंतर्दशा):** Not present in `reference/`. Needed to calibrate `dasha.year_length_days` (default `365.25`) and match exact table format.
- *(Note: `reference/` currently has Pages 2, 3, 4, 5 (×3 duplicates), and 7.)*

## 2. Sample Chart Birth Details (Acceptance Test)
- [ ] **Confirm exact birth place and birth time** for the 25/11/1987 printed report. Our script will report the astronomically inferred coordinates & IST time from Lagna/MC/cusps for confirmation only — never hardcoded into the engine.

## 3. Astrological Rule Confirmations
- [ ] **Sunrise definition:** Verify which sunrise definition (`disc_center_no_refraction`, `disc_center_refraction`, or `upper_limb_refraction`) matches the printed `मांदी` (`मकर 23:29:13`) and weekday.
- [ ] **Mandi vs Gulika formula:** Verify whether `मांदी` uses Saturn's 1/8th octant start, middle, or end (or classic Parashari Mandi ghatis) to match `मकर 23:29:13`.
- [ ] **भा.-सहंम (Bhagya Saham / Fortuna):** Sample Page 3 shows `भा.-सहंम` = `वृषभ 25:40:44` (`मृग 1`). Verify whether it uses standard Lot of Fortune (Asc + Moon − Sun for day birth) or another saham formula.
- [ ] **Underline markings in Lagna / Chandra Kundali:** On Page 3 and Page 5, `गुरु`, `राहू`, `केतू` (all retrograde) plus `चंद्र` and `मंगळ` are underlined. Confirm what the underline means (possibly combustion, dignity, aspect, or a specific rule in the original software).
- [ ] **अवकहडा `वश्य` (`चतु/जल`):** Confirm wording for Makar sign first half (`चतुष्पाद`) vs second half (`जलचर`).
- [ ] **अवकहडा `युंजा` (`अंत्य`) & `वर्ग` (`सिंह`):** Verify standard Marathi Panchang lookup tables for these rows.
- [ ] **घात चक्र:** Confirm standard Marathi Panchang table for `मकर` Rashi (`मास वैशाख`, `तिथी 4-9-14`, `दिवस मंगळवार`, `नक्षत्र रोहिणी`, `योग वैधृति`, `करण शकुनि`, `प्रहर 4`, `चंद्र सिंह`, `स्त्रीचंद्र वृश्चिक`).
- [ ] **पुष्कर नवमांश (Page 5):** Sample marks `बुध`, `रवि`, `प्लुटो` with Pushkar Navamsa flower symbol. Verify standard Pushkar Navamsa degree/pada table against those 3 planets.
- [ ] **मंगलिक (Page 3 top-left):** Sample prints `मंगलिक` with Mangala in House 7 (`तुळ`). Confirm exact Manglik Dosha rule (which houses from Lagna/Moon/Venus, cancellations).
- [ ] **शुभाशुभ ज्ञान (Page 7):** Verify exact rules & sources for `शुभ ग्रह`, `अशुभ ग्रह`, `मित्र राशी`, `मित्र लग्न`, `शुभ रत्न`, `शुभ उपरत्न`, `भाग्य रत्न`, `अनुकूल देवता`, `शुभ धातू`, `शुभ रंग`, `दिशा`, `वेळ`, `पदार्थ`, `अन्न`, `द्रव्य` before putting approved entries into `data/shubhashubh.yaml`.

## 4. Knowledge Base Entries
- [ ] All entries created in `data/knowledge/` start with `approved: false` and must be reviewed and approved by the user before appearing in reports or chatbot answers.
