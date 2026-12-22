"""Canonical astronomical and Jyotish lookup tables (Marathi + English)."""
from __future__ import annotations

RASHIS = [
    {"index": 0, "num": 1, "mr": "मेष", "en": "Aries", "lord": "Mars", "element": "Fire", "varna": "Kshatriya"},
    {"index": 1, "num": 2, "mr": "वृषभ", "en": "Taurus", "lord": "Venus", "element": "Earth", "varna": "Vaishya"},
    {"index": 2, "num": 3, "mr": "मिथुन", "en": "Gemini", "lord": "Mercury", "element": "Air", "varna": "Shudra"},
    {"index": 3, "num": 4, "mr": "कर्क", "en": "Cancer", "lord": "Moon", "element": "Water", "varna": "Brahmin"},
    {"index": 4, "num": 5, "mr": "सिंह", "en": "Leo", "lord": "Sun", "element": "Fire", "varna": "Kshatriya"},
    {"index": 5, "num": 6, "mr": "कन्या", "en": "Virgo", "lord": "Mercury", "element": "Earth", "varna": "Vaishya"},
    {"index": 6, "num": 7, "mr": "तुळ", "en": "Libra", "lord": "Venus", "element": "Air", "varna": "Shudra"},
    {"index": 7, "num": 8, "mr": "वृश्चिक", "en": "Scorpio", "lord": "Mars", "element": "Water", "varna": "Brahmin"},
    {"index": 8, "num": 9, "mr": "धनु", "en": "Sagittarius", "lord": "Jupiter", "element": "Fire", "varna": "Kshatriya"},
    {"index": 9, "num": 10, "mr": "मकर", "en": "Capricorn", "lord": "Saturn", "element": "Earth", "varna": "Vaishya"},
    {"index": 10, "num": 11, "mr": "कुंभ", "en": "Aquarius", "lord": "Saturn", "element": "Air", "varna": "Shudra"},
    {"index": 11, "num": 12, "mr": "मीन", "en": "Pisces", "lord": "Jupiter", "element": "Water", "varna": "Brahmin"},
]

RASHI_MR_TO_INDEX = {r["mr"]: r["index"] for r in RASHIS}
RASHI_MR_TO_INDEX["तुला"] = 6  # alternate spelling

ELEMENTS_MR = {"Fire": "अग्नि", "Earth": "भूमि", "Air": "वायु", "Water": "जल"}
VARNA_MR = {"Brahmin": "ब्राह्मण", "Kshatriya": "क्षत्रिय", "Vaishya": "वैश्य", "Shudra": "शूद्र"}

PLANET_NAMES = {
    "Asc": {"mr": "लग्न", "mr_short": "लग्न", "en": "Ascendant"},
    "Sun": {"mr": "रवि", "mr_short": "रवि", "en": "Sun"},
    "Moon": {"mr": "चंद्र", "mr_short": "चंद्र", "en": "Moon"},
    "Mars": {"mr": "मंगळ", "mr_short": "मंगळ", "en": "Mars"},
    "Mercury": {"mr": "बुध", "mr_short": "बुध", "en": "Mercury"},
    "Jupiter": {"mr": "गुरु", "mr_short": "गुरु", "en": "Jupiter"},
    "Venus": {"mr": "शुक्र", "mr_short": "शुक्र", "en": "Venus"},
    "Saturn": {"mr": "शनि", "mr_short": "शनि", "en": "Saturn"},
    "Rahu": {"mr": "राहू", "mr_short": "राहू", "en": "Rahu"},
    "Ketu": {"mr": "केतू", "mr_short": "केतू", "en": "Ketu"},
    "Uranus": {"mr": "हर्षल", "mr_short": "हर्षल", "en": "Uranus"},
    "Neptune": {"mr": "नेपच्यून", "mr_short": "नेप.", "en": "Neptune"},
    "Pluto": {"mr": "प्लुटो", "mr_short": "प्लुटो", "en": "Pluto"},
    "Mandi": {"mr": "मांदी", "mr_short": "मांदी", "en": "Mandi"},
    "BhagyaSaham": {"mr": "भा.-सहंम", "mr_short": "भा.-सहंम", "en": "Lot of Fortune"},
}

# Standard Vimshottari order and years (total = 120)
VIMSHOTTARI_ORDER = [
    ("Ketu", 7),
    ("Venus", 20),
    ("Sun", 6),
    ("Moon", 10),
    ("Mars", 7),
    ("Rahu", 18),
    ("Jupiter", 16),
    ("Saturn", 19),
    ("Mercury", 17),
]
VIMSHOTTARI_YEARS = dict(VIMSHOTTARI_ORDER)
VIMSHOTTARI_TOTAL_YEARS = 120.0

# 27 Nakshatras (13°20' = 800' each). Lord repeats in Vimshottari order.
NAKSHATRAS = [
    {"index": 0, "mr": "अश्विनी", "mr_short": "अश्विनी", "en": "Ashwini", "lord": "Ketu", "gana": "Deva", "yoni": "Horse", "nadi": "Adi"},
    {"index": 1, "mr": "भरणी", "mr_short": "भरणी", "en": "Bharani", "lord": "Venus", "gana": "Manushya", "yoni": "Elephant", "nadi": "Madhya"},
    {"index": 2, "mr": "कृत्तिका", "mr_short": "कृत्तिका", "en": "Krittika", "lord": "Sun", "gana": "Rakshasa", "yoni": "Sheep", "nadi": "Antya"},
    {"index": 3, "mr": "रोहिणी", "mr_short": "रोहिणी", "en": "Rohini", "lord": "Moon", "gana": "Manushya", "yoni": "Serpent", "nadi": "Antya"},
    {"index": 4, "mr": "मृग", "mr_short": "मृग", "en": "Mrigashira", "lord": "Mars", "gana": "Deva", "yoni": "Serpent", "nadi": "Madhya"},
    {"index": 5, "mr": "आर्द्रा", "mr_short": "आर्द्रा", "en": "Ardra", "lord": "Rahu", "gana": "Manushya", "yoni": "Dog", "nadi": "Adi"},
    {"index": 6, "mr": "पुनर्वसु", "mr_short": "पुनर्वसु", "en": "Punarvasu", "lord": "Jupiter", "gana": "Deva", "yoni": "Cat", "nadi": "Adi"},
    {"index": 7, "mr": "पुष्य", "mr_short": "पुष्य", "en": "Pushya", "lord": "Saturn", "gana": "Deva", "yoni": "Sheep", "nadi": "Madhya"},
    {"index": 8, "mr": "आश्लेषा", "mr_short": "आश्लेषा", "en": "Ashlesha", "lord": "Mercury", "gana": "Rakshasa", "yoni": "Cat", "nadi": "Antya"},
    {"index": 9, "mr": "मघा", "mr_short": "मघा", "en": "Magha", "lord": "Ketu", "gana": "Rakshasa", "yoni": "Rat", "nadi": "Antya"},
    {"index": 10, "mr": "पूर्वा फाल्गुनी", "mr_short": "पूर्वा-फा.", "en": "Purva Phalguni", "lord": "Venus", "gana": "Manushya", "yoni": "Rat", "nadi": "Madhya"},
    {"index": 11, "mr": "उत्तरा फाल्गुनी", "mr_short": "उत्तरा-फा.", "en": "Uttara Phalguni", "lord": "Sun", "gana": "Manushya", "yoni": "Cow", "nadi": "Adi"},
    {"index": 12, "mr": "हस्त", "mr_short": "हस्त", "en": "Hasta", "lord": "Moon", "gana": "Deva", "yoni": "Buffalo", "nadi": "Adi"},
    {"index": 13, "mr": "चित्रा", "mr_short": "चित्रा", "en": "Chitra", "lord": "Mars", "gana": "Rakshasa", "yoni": "Tiger", "nadi": "Madhya"},
    {"index": 14, "mr": "स्वाती", "mr_short": "स्वाती", "en": "Swati", "lord": "Rahu", "gana": "Deva", "yoni": "Buffalo", "nadi": "Antya"},
    {"index": 15, "mr": "विशाखा", "mr_short": "विशाखा", "en": "Vishakha", "lord": "Jupiter", "gana": "Rakshasa", "yoni": "Tiger", "nadi": "Antya"},
    {"index": 16, "mr": "अनुराधा", "mr_short": "अनुराधा", "en": "Anuradha", "lord": "Saturn", "gana": "Deva", "yoni": "Deer", "nadi": "Madhya"},
    {"index": 17, "mr": "ज्येष्ठा", "mr_short": "ज्येष्ठा", "en": "Jyeshtha", "lord": "Mercury", "gana": "Rakshasa", "yoni": "Deer", "nadi": "Adi"},
    {"index": 18, "mr": "मूळ", "mr_short": "मूळ", "en": "Mula", "lord": "Ketu", "gana": "Rakshasa", "yoni": "Dog", "nadi": "Adi"},
    {"index": 19, "mr": "पूर्वाषाढा", "mr_short": "पू.षाढा", "en": "Purva Ashadha", "lord": "Venus", "gana": "Manushya", "yoni": "Monkey", "nadi": "Madhya"},
    {"index": 20, "mr": "उत्तराषाढा", "mr_short": "उ.षाढा", "en": "Uttara Ashadha", "lord": "Sun", "gana": "Manushya", "yoni": "Mongoose", "nadi": "Antya"},
    {"index": 21, "mr": "श्रवण", "mr_short": "श्रवण", "en": "Shravana", "lord": "Moon", "gana": "Deva", "yoni": "Monkey", "nadi": "Antya"},
    {"index": 22, "mr": "धनिष्ठा", "mr_short": "धनिष्ठा", "en": "Dhanishta", "lord": "Mars", "gana": "Rakshasa", "yoni": "Lion", "nadi": "Madhya"},
    {"index": 23, "mr": "शततारका", "mr_short": "शततारका", "en": "Shatabhisha", "lord": "Rahu", "gana": "Rakshasa", "yoni": "Horse", "nadi": "Adi"},
    {"index": 24, "mr": "पूर्वा भाद्रपदा", "mr_short": "पू.भाद्र", "en": "Purva Bhadrapada", "lord": "Jupiter", "gana": "Manushya", "yoni": "Lion", "nadi": "Adi"},
    {"index": 25, "mr": "उत्तरा भाद्रपदा", "mr_short": "उ.भाद्र", "en": "Uttara Bhadrapada", "lord": "Saturn", "gana": "Manushya", "yoni": "Cow", "nadi": "Madhya"},
    {"index": 26, "mr": "रेवती", "mr_short": "रेवती", "en": "Revati", "lord": "Mercury", "gana": "Deva", "yoni": "Elephant", "nadi": "Antya"},
]

GANA_MR = {"Deva": "देव", "Manushya": "मनुष्य", "Rakshasa": "राक्षस"}
NADI_MR = {"Adi": "आद्य", "Madhya": "मध्य", "Antya": "अंत्य"}
YONI_MR = {
    "Horse": "अश्व", "Elephant": "गज", "Sheep": "मेष", "Serpent": "सर्प",
    "Dog": "श्वान", "Cat": "मार्जार", "Rat": "मूषक", "Cow": "गौ",
    "Buffalo": "महिष", "Tiger": "व्याघ्र", "Deer": "मृग", "Monkey": "वानर",
    "Mongoose": "नकुल", "Lion": "सिंह",
}

WEEKDAYS = [
    {"py_weekday": 0, "mr": "सोमवार", "en": "Monday", "lord": "Moon"},
    {"py_weekday": 1, "mr": "मंगळवार", "en": "Tuesday", "lord": "Mars"},
    {"py_weekday": 2, "mr": "बुधवार", "en": "Wednesday", "lord": "Mercury"},
    {"py_weekday": 3, "mr": "गुरुवार", "en": "Thursday", "lord": "Jupiter"},
    {"py_weekday": 4, "mr": "शुक्रवार", "en": "Friday", "lord": "Venus"},
    {"py_weekday": 5, "mr": "शनिवार", "en": "Saturday", "lord": "Saturn"},
    {"py_weekday": 6, "mr": "रविवार", "en": "Sunday", "lord": "Sun"},
]

YOGAS_27 = [
    ("विष्कंभ", "Vishkambha"), ("प्रीति", "Priti"), ("आयुष्मान", "Ayushman"),
    ("सौभाग्य", "Saubhagya"), ("शोभन", "Shobhana"), ("अतिगंड", "Atiganda"),
    ("सुकर्मा", "Sukarma"), ("धृति", "Dhriti"), ("शूल", "Shula"),
    ("गंड", "Ganda"), ("वृद्धि", "Vriddhi"), ("ध्रुव", "Dhruva"),
    ("व्याघात", "Vyaghata"), ("हर्षण", "Harshana"), ("वज्र", "Vajra"),
    ("सिद्धि", "Siddhi"), ("व्यतीपात", "Vyatipata"), ("वरीयान", "Variyan"),
    ("परिघ", "Parigha"), ("शिव", "Shiva"), ("सिद्ध", "Siddha"),
    ("साध्य", "Sadhya"), ("शुभ", "Shubha"), ("शुक्ल", "Shukla"),
    ("ब्रह्म", "Brahma"), ("ऐंद्र", "Indra"), ("वैधृति", "Vaidhriti"),
]

# 7 repeating (chara) karanas + 4 fixed (sthira) karanas
CHARA_KARANAS = [
    ("बव", "Bava"), ("बालव", "Balava"), ("कौलव", "Kaulava"),
    ("तैतिल", "Taitila"), ("गरज", "Garaja"), ("वणिज", "Vanija"),
    ("विष्टी", "Vishti"),
]
STHIRA_KARANAS = {
    0: ("किंस्तुघ्न", "Kimstughna"),   # Shukla 1 first half
    57: ("शकुनि", "Shakuni"),         # Krishna 14 second half
    58: ("चतुष्पाद", "Chatushpada"),  # Amavasya first half
    59: ("नाग", "Naga"),              # Amavasya second half
}

# Classical Pushkar Navamsa padas (1-indexed) per rashi element (BPHS / classical Jyotish)
# Fire (1,5,9): 7th & 9th navamsa -> Libra (7), Sagittarius (9)
# Earth (2,6,10): 3rd & 5th navamsa -> Pisces (12), Taurus (2)
# Air (3,7,11): 6th & 8th navamsa -> Pisces (12), Taurus (2)
# Water (4,8,12): 1st & 3rd navamsa -> Cancer (4), Virgo (6)
# Note: All Pushkar Navamsas fall in benefic signs: Taurus, Cancer, Virgo, Libra, Sagittarius, Pisces.
PUSHKAR_NAVAMSA_INDEX_BY_ELEMENT = {
    "Fire": (7, 9),    # 1-indexed navamsa within sign
    "Earth": (3, 5),
    "Air": (6, 8),
    "Water": (1, 3),
}

# Classical Tara names (1 to 9)
TARAS = [
    {"index": 0, "mr": "जन्म", "en": "Janma"},
    {"index": 1, "mr": "संपत", "en": "Sampat"},
    {"index": 2, "mr": "विपत", "en": "Vipat"},
    {"index": 3, "mr": "क्षेम", "en": "Kshema"},
    {"index": 4, "mr": "प्रत्यरी", "en": "Pratyari"},
    {"index": 5, "mr": "साधक", "en": "Sadhak"},
    {"index": 6, "mr": "वध", "en": "Vadha"},
    {"index": 7, "mr": "मैत्री", "en": "Maitri"},
    {"index": 8, "mr": "अधि-मैत्री", "en": "Ati-Maitri"},
]

# Baladi Avastha labels
AVASTHA_MR = {
    "Bala": "बाल",
    "Kumara": "कुमार",
    "Yuva": "युवा",
    "Vriddha": "वृद्ध",
    "Mrita": "मृत",
}
