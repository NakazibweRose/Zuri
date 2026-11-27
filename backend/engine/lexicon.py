"""Experience tags and multilingual keywords used for intent-based search.

The rule-based matcher works with no internet and no API keys. When an LLM or
Sunbird translation is configured, queries are also translated/interpreted and
the results are merged, so these lists only need the most common words.

Luganda (lg) and Acholi (ach) words are a starting set and should be extended
and reviewed by native speakers.
"""

TAGS = {
    "ostrich": {"label": {"en": "Ostriches", "sw": "Mbuni", "de": "Strauße", "zh": "鸵鸟"},
                "terms": ["ostrich", "ostriches", "mbuni", "strauss", "strausse", "straussen", "鸵鸟"]},
    "elephant": {"label": {"en": "Elephants", "sw": "Tembo", "de": "Elefanten", "zh": "大象", "lg": "Enjovu"},
                 "terms": ["elephant", "tembo", "ndovu", "elefant", "大象", "enjovu", "lyec"]},
    "lion": {"label": {"en": "Lions", "sw": "Simba", "de": "Löwen", "zh": "狮子", "lg": "Empologoma"},
             "terms": ["lion", "simba", "lowe", "loewe", "lowen", "狮子", "狮", "empologoma", "labwor"]},
    "gorilla": {"label": {"en": "Gorillas", "sw": "Sokwe-mtu", "de": "Gorillas", "zh": "大猩猩"},
                "terms": ["gorilla", "sokwe mtu", "sokwe-mtu", "ngagi", "gorila", "大猩猩"]},
    "chimpanzee": {"label": {"en": "Chimpanzees", "sw": "Sokwe", "de": "Schimpansen", "zh": "黑猩猩"},
                   "terms": ["chimp", "chimpanzee", "sokwe", "schimpanse", "黑猩猩"]},
    "rhino": {"label": {"en": "Rhinos", "sw": "Vifaru", "de": "Nashörner", "zh": "犀牛", "lg": "Enkula"},
              "terms": ["rhino", "rhinoceros", "kifaru", "vifaru", "nashorn", "nashorner", "犀牛", "enkula"]},
    "giraffe": {"label": {"en": "Giraffes", "sw": "Twiga", "de": "Giraffen", "zh": "长颈鹿", "lg": "Entugga"},
                "terms": ["giraffe", "twiga", "giraffe", "长颈鹿", "entugga", "entuga"]},
    "zebra": {"label": {"en": "Zebras", "sw": "Punda milia", "de": "Zebras", "zh": "斑马", "lg": "Entulege"},
              "terms": ["zebra", "punda milia", "斑马", "entulege"]},
    "hippo": {"label": {"en": "Hippos", "sw": "Viboko", "de": "Flusspferde", "zh": "河马", "lg": "Envubu"},
              "terms": ["hippo", "hippopotamus", "kiboko", "viboko", "flusspferd", "nilpferd", "河马", "envubu"]},
    "wildlife": {"label": {"en": "Wildlife", "sw": "Wanyamapori", "de": "Tierwelt", "zh": "野生动物", "lg": "Ensolo"},
                 "terms": ["wildlife", "animal", "animals", "safari", "game drive", "big five", "wanyama", "wanyamapori",
                           "tiere", "tier", "wildtiere", "动物", "野生动物", "ensolo", "lee"]},
    "birds": {"label": {"en": "Birdwatching", "sw": "Ndege", "de": "Vogelbeobachtung", "zh": "观鸟", "lg": "Ebinyonyi"},
              "terms": ["bird", "birds", "birding", "birdwatching", "bird watching", "ndege", "vogel", "vogel",
                        "vogelbeobachtung", "鸟类", "观鸟", "看鸟", "ebinyonyi", "ekinyonyi", "winyo"]},
    "shoebill": {"label": {"en": "Shoebill", "sw": "Shoebill", "de": "Schuhschnabel", "zh": "鲸头鹳"},
                 "terms": ["shoebill", "schuhschnabel", "鲸头鹳"]},
    "waterfall": {"label": {"en": "Waterfalls", "sw": "Maporomoko", "de": "Wasserfälle", "zh": "瀑布"},
                  "terms": ["waterfall", "waterfalls", "falls", "maporomoko", "wasserfall", "wasserfalle", "瀑布",
                            "amazzi agagwa"]},
    "culture": {"label": {"en": "Culture", "sw": "Utamaduni", "de": "Kultur", "zh": "文化", "lg": "Obuwangwa"},
                "terms": ["culture", "cultural", "tradition", "traditional", "dance", "heritage", "village", "local people",
                          "utamaduni", "jadi", "ngoma", "kultur", "tradition", "tanz", "文化", "传统", "舞蹈",
                          "obuwangwa", "ennono", "amazina", "myel"]},
    "history": {"label": {"en": "History", "sw": "Historia", "de": "Geschichte", "zh": "历史", "lg": "Ebyafaayo"},
                "terms": ["history", "historical", "king", "kings", "tomb", "tombs", "unesco", "historia", "geschichte",
                          "konig", "历史", "国王", "ebyafaayo", "kabaka"]},
    "music": {"label": {"en": "Music & dance", "sw": "Muziki na ngoma", "de": "Musik & Tanz", "zh": "音乐与舞蹈"},
              "terms": ["music", "drum", "drums", "muziki", "musik", "音乐", "ennyimba", "engoma"]},
    "adventure": {"label": {"en": "Adventure", "sw": "Michezo ya kusisimua", "de": "Abenteuer", "zh": "探险"},
                  "terms": ["adventure", "adrenaline", "extreme", "bungee", "abseil", "abseiling", "quad", "kusisimua",
                            "abenteuer", "冒险", "刺激", "蹦极"]},
    "rafting": {"label": {"en": "Rafting & kayaking", "sw": "Rafting", "de": "Rafting", "zh": "漂流"},
                "terms": ["rafting", "raft", "kayak", "kayaking", "white water", "whitewater", "漂流", "皮划艇"]},
    "hiking": {"label": {"en": "Hiking", "sw": "Matembezi", "de": "Wandern", "zh": "徒步", "lg": "Okutambula"},
               "terms": ["hike", "hiking", "trek", "trekking", "walk", "walking", "climb", "matembezi", "kutembea",
                         "kupanda mlima", "wandern", "wanderung", "徒步", "登山", "okutambula", "okulinnya"]},
    "boat": {"label": {"en": "Boat trips", "sw": "Safari za mashua", "de": "Bootstouren", "zh": "乘船", "lg": "Eryato"},
             "terms": ["boat", "cruise", "canoe", "ferry", "mashua", "mtumbwi", "boot", "bootsfahrt", "kanu", "船",
                       "游船", "独木舟", "eryato", "amaato"]},
    "lake": {"label": {"en": "Lakes & islands", "sw": "Maziwa na visiwa", "de": "Seen & Inseln", "zh": "湖泊与岛屿", "lg": "Ennyanja"},
             "terms": ["lake", "lakes", "island", "islands", "ziwa", "maziwa", "kisiwa", "visiwa", "insel", "inseln",
                       "湖", "岛", "ennyanja", "ekizinga", "ebizinga", "nam"]},
    "beach": {"label": {"en": "Beaches", "sw": "Fukwe", "de": "Strände", "zh": "海滩"},
              "terms": ["beach", "beaches", "sand", "ufukwe", "fukwe", "strand", "海滩", "沙滩"]},
    "honeymoon": {"label": {"en": "Honeymoon & quiet", "sw": "Fungate na utulivu", "de": "Flitterwochen & Ruhe", "zh": "蜜月与宁静"},
                  "terms": ["honeymoon", "romantic", "romance", "couple", "quiet", "peaceful", "fungate", "utulivu",
                            "flitterwochen", "romantisch", "ruhig", "蜜月", "浪漫", "安静", "情侣"]},
    "relax": {"label": {"en": "Relaxing", "sw": "Mapumziko", "de": "Entspannung", "zh": "放松", "lg": "Okuwummula"},
              "terms": ["relax", "relaxing", "rest", "chill", "calm", "pumzika", "mapumziko", "entspannen",
                        "entspannung", "放松", "休息", "okuwummula"]},
    "family": {"label": {"en": "Family-friendly", "sw": "Kwa familia", "de": "Familienfreundlich", "zh": "适合家庭", "lg": "Amaka"},
               "terms": ["family", "families", "kid", "kids", "child", "children", "familia", "watoto", "familie",
                         "kinder", "家庭", "孩子", "儿童", "亲子", "abaana", "amaka", "lutino"]},
    "budget": {"label": {"en": "Affordable", "sw": "Bei nafuu", "de": "Günstig", "zh": "实惠"},
               "terms": ["affordable", "cheap", "budget", "low cost", "inexpensive", "bei nafuu", "nafuu", "rahisi",
                         "gunstig", "billig", "preiswert", "便宜", "实惠", "经济"]},
    "coffee": {"label": {"en": "Coffee", "sw": "Kahawa", "de": "Kaffee", "zh": "咖啡", "lg": "Emmwanyi"},
               "terms": ["coffee", "kahawa", "kaffee", "咖啡", "emmwanyi"]},
    "photography": {"label": {"en": "Photography", "sw": "Upigaji picha", "de": "Fotografie", "zh": "摄影"},
                    "terms": ["photo", "photos", "photograph", "photography", "picture", "pictures", "picha",
                              "foto", "fotografieren", "拍照", "摄影", "ebifaananyi"]},
    "nature": {"label": {"en": "Nature", "sw": "Mazingira", "de": "Natur", "zh": "自然风光", "lg": "Obutonde"},
               "terms": ["nature", "scenery", "landscape", "forest", "mountain", "green", "asili", "mazingira", "msitu",
                         "mlima", "natur", "wald", "berg", "landschaft", "自然", "森林", "山", "风景",
                         "obutonde", "ekibira", "olusozi"]},
    "near-kampala": {"label": {"en": "Near Kampala", "sw": "Karibu na Kampala", "de": "Nahe Kampala", "zh": "坎帕拉附近"},
                     "terms": ["near kampala", "close to kampala", "day trip", "weekend", "karibu na kampala",
                               "tagesausflug", "wochenende", "一日游", "周末", "okumpi ne kampala"]},
    "remote": {"label": {"en": "Remote & off the beaten track", "sw": "Mbali", "de": "Abgelegen", "zh": "偏远秘境"},
               "terms": ["remote", "off the beaten", "untouched", "wild", "abgelegen", "偏远"]},
}

# Words that mean "the traveller also wants somewhere to sleep".
STAY_TERMS = ["stay", "stay overnight", "overnight", "accommodation", "hotel", "lodge", "sleep", "night",
              "homestay", "guesthouse", "malazi", "kulala", "hoteli", "unterkunft", "ubernachten", "hotel",
              "住宿", "酒店", "过夜", "okusula", "buto"]

# USSD / IVR category menu → tags
CATEGORY_TAGS = {
    "1": ["wildlife"],
    "2": ["waterfall", "hiking"],
    "3": ["culture", "history"],
    "4": ["birds"],
    "5": ["adventure", "rafting"],
    "6": ["lake", "relax", "honeymoon"],
}


def label(tag, lang):
    info = TAGS.get(tag)
    if not info:
        return tag
    if info["label"].get(lang):
        return info["label"][lang]
    if lang != "en":
        from . import translate  # saved machine translation, if any
        mt = translate.cached(info["label"]["en"], lang)
        if mt:
            return mt
    return info["label"]["en"]
