"""유튜브 쇼츠용 '주제 제목' (형 12/12).

유튜브는 인스타처럼 날짜순으로 보지 않음 → 날짜가 필요한 콘텐츠(시장 브리프·YES OR NO·동전 던지기)만 날짜를 남기고,
나머지는 "12월 11일 오늘의 ~" 대신 주제·궁금증 제목으로 ("플라밍고가 분홍색인 이유").

규칙
- 제목이 묻는 답은 반드시 영상 안에 있어야 함 (데이터에 있는 사실·설명에서만 뽑음. 낚시 X, AI가 지어내지 않음).
- 긍정적·귀엽게. 종목 이야기 X.
- 같은 함수가 섬네일 글씨(thumb 두 줄)와 유튜브 제목(title)을 같이 정함 → 둘이 항상 같은 주제.

topic(kind, region, ident, day) → {"title": ..., "thumb": (윗줄, 큰 아랫줄)} 또는 None(= 예전 방식, 날짜 붙는 시리즈)
ident = 시리즈마다 그날 주인공 (디저트·도시 = key, 아기 동물·동물 상식 = 이름, 넷플릭스·책 = 작품 이름, 나들이 = 장소)
"""
import datetime as dt, re

DATED = {"morning", "close", "wrap", "ahead", "yesno", "dart"}   # 날짜가 필요한 콘텐츠 → 예전 제목 그대로

# ---------------------------------------------------------------- 오늘의 요리 (data/dishes.json key, 형 12/14). 답이 영상(재료·4단계·한 줄 설명)에 있는 것만
DISH = {
    "aglio": (("재료 3개면 끝", "알리오 올리오"), "재료 3개로 끝내는 알리오 올리오",
              ("JUST 3 INGREDIENTS", "AGLIO E OLIO"), "Spaghetti Aglio e Olio with Just 3 Ingredients"),
    "steak": (("스테이크 하우스 비법", "버터 끼얹기"), "집에서 스테이크 하우스처럼 굽는 비법",
              ("THE STEAKHOUSE SECRET", "BUTTER BASTE"), "The Steakhouse Secret to Pan-Seared Steak at Home"),
    "pizza": (("반죽부터 직접", "홈메이드 피자"), "생각보다 쉬운 홈메이드 피자, 반죽부터",
              ("FROM SCRATCH", "HOMEMADE PIZZA"), "Homemade Pepperoni Pizza from Scratch"),
    "smashburger": (("꾹 누르면 바삭", "스매시 버거"), "꾹 눌러 굽는 스매시 버거가 바삭한 이유",
                    ("WHY SMASH IT?", "SMASH BURGERS"), "Why Smash Burgers Get Those Crispy Edges"),
    "friedchicken": (("두 번 튀기는 이유", "바삭 프라이드치킨"), "치킨을 두 번 튀기는 이유",
                     ("THE SECRET: FRY TWICE", "FRIED CHICKEN"), "Why You Should Fry Chicken Twice"),
    "kimchifriedrice": (("찬밥 구출 작전", "김치볶음밥"), "찬밥으로 만드는 15분 김치볶음밥",
                        ("LEFTOVER RICE?", "KIMCHI FRIED RICE"), "Got Leftover Rice? 15-Minute Kimchi Fried Rice"),
    "porkbelly": (("뒤집기는 한 번만", "삼겹살 구이"), "삼겹살은 몇 번 뒤집어야 할까?",
                  ("KOREAN BBQ AT HOME", "PORK BELLY"), "Korean BBQ Pork Belly at Home"),
    "kimchistew": (("깊은 맛의 비밀", "김치찌개"), "김치찌개 깊은 맛의 비밀",
                   ("KOREAN COMFORT FOOD", "KIMCHI STEW"), "Kimchi Stew: Korea's Ultimate Comfort Food"),
}

# ---------------------------------------------------------------- 디저트 (data/desserts.json key)
# 답이 영상(재료·4단계·한 줄 설명)에 있는 것만
DESSERT = {
    "gingerbread": (("집에서 굽는", "진저브레드 쿠키"), "집에서 굽는 진저브레드 쿠키 🎄 레시피",
                    ("BAKE AT HOME", "GINGERBREAD COOKIES"), "How to Make Gingerbread Cookies at Home 🎄"),
    "brownie": (("볼 하나로 끝", "꾸덕 브라우니"), "볼 하나로 끝내는 꾸덕 브라우니",
                ("JUST ONE BOWL", "FUDGY BROWNIES"), "One-Bowl Fudgy Brownies"),
    "bananabread": (("까만 바나나의 변신", "바나나 브레드"), "까맣게 익은 바나나, 버리지 마세요 | 바나나 브레드",
                    ("SPOTTY BANANAS?", "BANANA BREAD"), "Don't Toss Those Spotty Bananas | Banana Bread"),
    "chocochip": (("실패 없는", "초코칩 쿠키"), "실패 없는 초코칩 쿠키 레시피",
                  ("FOOLPROOF", "CHOCOLATE CHIP COOKIES"), "Foolproof Chocolate Chip Cookies"),
    "buttercookie": (("한 번에 30개", "버터 쿠키"), "버터 향 가득, 한 번에 30개 굽는 버터 쿠키",
                     ("30 AT ONCE", "BUTTER COOKIES"), "Easy Butter Cookies, 30 at Once"),
    "strawberrycake": (("집에서 만드는", "딸기 생크림 케이크"), "집에서 만드는 딸기 생크림 케이크",
                       ("HOMEMADE", "STRAWBERRY CREAM CAKE"), "Homemade Strawberry Cream Cake"),
    "chococake": (("촉촉함의 비밀", "원볼 초코 케이크"), "초코 케이크가 촉촉해지는 비밀",
                  ("THE SECRET TO", "MOIST CHOCOLATE CAKE"), "The Secret to a Super Moist Chocolate Cake"),
    "cupcake": (("아이랑 같이 꾸미는", "바닐라 컵케이크"), "아이랑 같이 꾸미는 바닐라 컵케이크",
                ("DECORATE WITH KIDS", "VANILLA CUPCAKES"), "Vanilla Cupcakes to Decorate with Your Kids"),
    "pancake": (("언제 뒤집을까?", "폭신 팬케이크"), "팬케이크, 언제 뒤집어야 폭신할까?",
                ("WHEN TO FLIP?", "FLUFFY PANCAKES"), "When to Flip Pancakes So They Stay Fluffy"),
    "applecrumble": (("파이보다 쉬운", "사과 크럼블"), "파이보다 쉬운 사과 크럼블",
                     ("EASIER THAN PIE", "APPLE CRUMBLE"), "Easier Than Pie: Apple Crumble"),
    "bbmuffin": (("35분 완성", "블루베리 머핀"), "35분 완성 블루베리 머핀",
                 ("READY IN 35 MIN", "BLUEBERRY MUFFINS"), "Blueberry Muffins Ready in 35 Minutes"),
    "lemoncake": (("레몬 글레이즈 주르륵", "레몬 파운드케이크"), "레몬 글레이즈 주르륵, 레몬 파운드케이크",
                  ("LEMON GLAZE", "LEMON POUND CAKE"), "Lemon Pound Cake with a Lemon Glaze"),
    "basquecheese": (("일부러 태우는", "바스크 치즈케이크"), "일부러 태우는 치즈케이크? 바스크 치즈케이크",
                     ("BURNT ON PURPOSE", "BASQUE CHEESECAKE"), "The Cheesecake You Burn on Purpose"),
}

# ---------------------------------------------------------------- 도시 (data/cities.json key) — 답은 명소 설명에 있음
CITY_KR = {
    "paris": (("에펠탑은", "언제 반짝일까?"), "에펠탑은 언제 반짝일까? | 파리 여행"),
    "kyoto": (("주황색 터널의 정체", "후시미 이나리"), "교토 주황색 터널의 정체 | 교토 여행"),
    "tokyo": (("신호 한 번에 수천 명", "시부야 교차로"), "신호 한 번에 수천 명이 건너는 곳 | 도쿄 여행"),
    "osaka": (("'오사카의 부엌'은", "어디일까?"), "200년 된 '오사카의 부엌'은 어디? | 오사카 여행"),
    "taipei": (("비 오는 날", "더 예쁜 골목"), "비 오는 날 더 예쁜 홍등 골목 | 타이베이 여행"),
    "hongkong": (("매일 밤 8시", "홍콩에선 무슨 일이?"), "매일 밤 8시, 홍콩에서 생기는 일 | 홍콩 여행"),
    "singapore": (("밤마다 무료 빛 쇼", "슈퍼트리"), "밤마다 무료 빛 쇼가 열리는 나무 | 싱가포르 여행"),
    "bangkok": (("새벽 사원은", "언제 봐야 예쁠까?"), "방콕 '새벽 사원', 언제 봐야 제일 예쁠까? | 방콕 여행"),
    "dubai": (("세계에서 제일 높은", "빌딩은 몇 m?"), "세계에서 가장 높은 빌딩은 몇 m? | 두바이 여행"),
    "istanbul": (("유럽에서 아시아까지", "배로 20분"), "유럽에서 아시아까지 배로 20분 | 이스탄불 여행"),
    "london": (("800만 점 박물관이", "무료?"), "800만 점 박물관이 무료인 도시 | 런던 여행"),
    "rome": (("트레비 분수에", "동전 던지는 이유"), "트레비 분수에 동전을 던지는 이유 | 로마 여행"),
    "venice": (("길 대신", "운하가 있는 도시"), "길 대신 운하가 있는 도시 | 베네치아 여행"),
    "barcelona": (("1882년부터", "아직 공사 중?"), "1882년부터 아직 공사 중인 성당 | 바르셀로나 여행"),
    "prague": (("매 정시 인형이", "나오는 시계"), "매 정시 인형이 나오는 600년 된 시계 | 프라하 여행"),
    "lisbon": (("100년 된", "노란 트램"), "100년 된 노란 트램 타고 언덕 오르기 | 리스본 여행"),
    "amsterdam": (("렘브란트 '야경'", "진짜 보는 곳"), "렘브란트 '야경'을 진짜로 보는 곳 | 암스테르담 여행"),
    "budapest": (("도시 아래", "온천이 흐른다"), "도시 아래 온천이 흐르는 곳 | 부다페스트 여행"),
    "sydney": (("다리 꼭대기까지", "걸어서?"), "하버 브리지 꼭대기까지 걸어서 올라간다? | 시드니 여행"),
    "newyork": (("모나코보다 큰", "공원이 있다?"), "모나코보다 큰 공원이 도시 한가운데 | 뉴욕 여행"),
}
CITY_US = {
    "newyork": (("A PARK BIGGER", "THAN MONACO"), "A Park Bigger Than an Entire Country | New York City"),
    "sanfrancisco": (("THE WORLD'S LAST", "MANUAL CABLE CARS"), "The World's Last Manually Run Cable Cars | San Francisco"),
    "chicago": (("A LAKE THAT FEELS", "LIKE AN OCEAN"), "A Lake So Big It Feels Like an Ocean | Chicago"),
    "lasvegas": (("RED CLIFFS", "30 MIN FROM THE STRIP"), "Red Cliffs 30 Minutes from the Strip | Las Vegas"),
    "seattle": (("THE MARKET", "WHERE FISH FLY"), "The Market Where Fish Fly | Seattle"),
    "miami": (("PASTEL 1930S", "BUILDINGS"), "Pastel 1930s Buildings That Glow at Night | Miami"),
    "sandiego": (("SEA LIONS", "ON THE ROCKS"), "Where Sea Lions Lounge on the Rocks | San Diego"),
    "honolulu": (("HIKE A", "VOLCANIC CRATER"), "Hike a Volcanic Crater with a Big View | Honolulu"),
    "washingtondc": (("SEE A REAL", "SPACE SHUTTLE"), "See a Real Space Shuttle | Washington, D.C."),
    "boston": (("ONE RED-BRICK LINE", "16 HISTORIC SITES"), "One Red-Brick Line, 16 Historic Sites | Boston"),
    "nashville": (("A RADIO SHOW", "SINCE 1925"), "America's Longest-Running Radio Show | Nashville"),
    "austin": (("TALLER THAN", "THE U.S. CAPITOL"), "A Capitol Built Taller Than the U.S. Capitol | Austin"),
    "denver": (("THE STEP THAT'S", "EXACTLY 1 MILE UP"), "The Step That's Exactly One Mile High | Denver"),
    "portland": (("10,000 ROSE BUSHES", "FREE TO VISIT"), "10,000 Rose Bushes, Free to Visit | Portland"),
}

# ---------------------------------------------------------------- 동물 상식 (facts.FACTS 영어 이름) — 답 = 영상의 두 줄
FACT = {
    "Sea otter": (("해달이 손잡고", "자는 이유"), ("WHY SEA OTTERS", "HOLD HANDS")),
    "Octopus": (("문어 심장은", "몇 개일까?"), ("HOW MANY HEARTS", "DOES AN OCTOPUS HAVE?")),
    "Wombat": (("웜뱃 똥은", "무슨 모양?"), ("WHAT SHAPE IS", "WOMBAT POOP?")),
    "Koala": (("코알라 지문의", "반전"), ("KOALA FINGERPRINTS", "LOOK LIKE...?")),
    "Flamingo": (("플라밍고가", "분홍색인 이유"), ("WHY ARE", "FLAMINGOS PINK?")),
    "Gentoo penguin": (("젠투펭귄의", "청혼 선물은?"), ("A PENGUIN'S", "PROPOSAL GIFT?")),
    "Elephant": (("거울 속 자신을", "알아보는 동물"), ("IT KNOWS ITSELF", "IN A MIRROR")),
    "Crow": (("까마귀는 사람 얼굴을", "기억할까?"), ("DO CROWS", "REMEMBER FACES?")),
    "Sloth": (("나무늘보가", "땅에 내려오는 이유"), ("WHY SLOTHS", "CLIMB DOWN")),
    "Giraffe": (("기린 혀가", "검푸른 이유"), ("WHY GIRAFFE", "TONGUES ARE DARK")),
    "Hummingbird": (("뒤로 나는 새가", "있다?"), ("THE BIRD THAT", "FLIES BACKWARD")),
    "Dolphin": (("돌고래에게도", "이름이 있다?"), ("DO DOLPHINS", "HAVE NAMES?")),
    "Squirrel": (("다람쥐 덕분에", "숲이 자란다?"), ("HOW SQUIRRELS", "PLANT FORESTS")),
    "Axolotl": (("다리가 다시 자라는", "아홀로틀"), ("IT CAN REGROW", "ITS LEGS")),
    "Cat": (("고양이 야옹은", "누구에게 할까?"), ("WHO ARE", "CAT MEOWS FOR?")),
    "Dog": (("강아지 코는", "지문이다?"), ("A DOG'S NOSE", "IS A FINGERPRINT")),
    "Owl": (("올빼미가 목을", "돌리는 이유"), ("WHY OWLS", "TURN THEIR HEADS")),
    "Pig": (("돼지가 진흙 목욕을", "하는 이유"), ("WHY PIGS", "ROLL IN MUD")),
    "Zebra": (("얼룩말 줄무늬는", "다 같을까?"), ("ARE ZEBRA STRIPES", "ALL THE SAME?")),
    "Hippo": (("하마의 붉은 땀", "정체는?"), ("A HIPPO'S", "RED SUNSCREEN")),
    "Polar bear": (("북극곰은 사실", "하얗지 않다?"), ("POLAR BEARS", "AREN'T WHITE?")),
    "Butterfly": (("나비는 어디로", "맛을 볼까?"), ("BUTTERFLIES", "TASTE WITH...?")),
    "Kangaroo": (("캥거루가", "못 하는 것"), ("WHAT KANGAROOS", "CAN'T DO")),
    "Jellyfish": (("뇌도 심장도", "없는 동물"), ("NO BRAIN.", "NO HEART.")),
    "Rat": (("쥐도", "웃을까?"), ("DO RATS", "LAUGH?")),
    "Honeybee": (("꿀벌이", "춤추는 이유"), ("WHY BEES", "DANCE")),
    "Chameleon": (("카멜레온 혀는", "얼마나 길까?"), ("HOW LONG IS A", "CHAMELEON'S TONGUE?")),
    "Ostrich": (("타조 눈이", "뇌보다 크다?"), ("ITS EYE IS BIGGER", "THAN ITS BRAIN")),
    "Platypus": (("알을 낳는", "포유류"), ("A MAMMAL THAT", "LAYS EGGS")),
    "Goldfish": (("금붕어 기억력", "진짜 3초?"), ("GOLDFISH MEMORY", "3 SECONDS?")),
    "Orca": (("범고래 무리의", "리더는?"), ("WHO LEADS", "AN ORCA POD?")),
    "Seahorse": (("새끼를 낳는", "아빠 해마"), ("DADS THAT", "GIVE BIRTH")),
    "Pigeon": (("피카소를 알아보는", "비둘기"), ("PIGEONS KNOW", "MONET FROM PICASSO")),
    "Shark": (("상어 몸에", "뼈가 없다?"), ("SHARKS HAVE", "NO BONES?")),
    "Cheetah": (("치타는", "어떻게 울까?"), ("CHEETAHS", "CAN'T ROAR")),
    "Cow": (("소에게도", "단짝이 있다"), ("COWS HAVE", "BEST FRIENDS")),
    "Horse": (("말은", "서서 잘까?"), ("DO HORSES SLEEP", "STANDING UP?")),
    "Starfish": (("피가 없는", "불가사리"), ("STARFISH HAVE", "NO BLOOD")),
    "Puffin": (("퍼핀 부리에", "물고기 몇 마리?"), ("HOW MANY FISH", "FIT IN ITS BEAK?")),
    "Capybara": (("모두가 올라타는", "카피바라"), ("EVERYONE SITS", "ON CAPYBARAS")),
    "Snail": (("달팽이 이빨은", "몇 개?"), ("HOW MANY TEETH", "DOES A SNAIL HAVE?")),
}

# 아기 동물: 영상은 귀여운 장면뿐(설명 없음) → 정보 약속 X, 귀여움만. 날마다 문구 바꿈
BABY_KR = ["귀여움 폭발", "심장 조심", "보기만 해도 힐링", "오늘의 귀여움 담당"]
BABY_US = ["CUTENESS OVERLOAD", "TOO CUTE TO HANDLE", "INSTANT MOOD BOOST", "PURE CUTENESS"]
MOOD = {"winter": (("눈 내리는", "겨울 풍경"), "눈 내리는 겨울 풍경 보며 잠깐 쉬어 가요 ❄️", ("SNOWY", "WINTER SCENES"), "Snowy Winter Scenes to Slow Down ❄️"),
        "spring": (("꽃 피는", "봄 풍경"), "꽃 피는 봄 풍경 보며 잠깐 쉬어 가요 🌸", ("SPRING", "BLOOMS"), "Spring Blooms to Slow Down 🌸"),
        "summer": (("시원한", "여름 풍경"), "시원한 여름 풍경 보며 잠깐 쉬어 가요 🌊", ("SUMMER", "NIGHTS"), "Calm Summer Scenes to Unwind 🌊"),
        "fall": (("가을", "산책 풍경"), "가을 산책 풍경 보며 잠깐 쉬어 가요 🍂", ("AUTUMN", "WALK"), "A Cozy Autumn Walk 🍂")}


def _season(day):
    m = day.month
    return "winter" if m in (12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "fall"


def _title_case(s):
    small = {"a", "an", "the", "of", "in", "on", "to", "from", "for", "with", "at", "and", "by"}
    out = []
    for i, w in enumerate(s.split()):
        lw = w.lower()
        if "." in w.strip(".?!") or w.isdigit(): out.append(w)          # U.S., D.C., 숫자
        elif i and lw in small: out.append(lw)
        else: out.append(lw[:1].upper() + lw[1:])
    return " ".join(out)


def _day(day):
    if isinstance(day, dt.date): return day
    try: return dt.date.fromisoformat(str(day)[:10])
    except Exception: return dt.date.today()


def topic(kind, region, ident="", day=None):
    """주제 제목. 날짜가 필요한 시리즈나 모르는 주인공이면 None → 예전 방식."""
    if kind in DATED: return None
    ko = region == "kr"; day = _day(day); ident = (ident or "").strip()
    if kind == "dessert":
        e = DESSERT.get(ident)
        if not e: return None
        return {"thumb": e[0], "title": e[1]} if ko else {"thumb": e[2], "title": e[3]}
    if kind == "dish":
        e = DISH.get(ident)
        if not e: return None
        return {"thumb": e[0], "title": e[1]} if ko else {"thumb": e[2], "title": e[3]}
    if kind == "city":
        e = (CITY_KR if ko else CITY_US).get(ident)
        if not e: return None
        return {"thumb": e[0], "title": e[1]}
    if kind == "facts":
        e = FACT.get(ident) or next((v for k, v in FACT.items() if k.lower() == ident.lower()), None)
        if not e: return None
        t = e[0 if ko else 1]; title = f"{t[0]} {t[1]}" if ko else _title_case(f"{t[0]} {t[1]}")
        nm = _fact_name(ident, ko)  # 제목에 동물 이름이 없으면 뒤에 붙임 (검색용)
        if nm and nm.lower().split()[-1] not in title.lower(): title += f" | {nm}"
        return {"thumb": t, "title": title}
    if kind in ("baby", "puppy"):
        if not ident: return None
        k = day.toordinal() % len(BABY_KR)
        if ko: return {"thumb": (BABY_KR[k], ident), "title": f"{BABY_KR[k]} {ident} 🐾"}
        nm = ident if ident.lower().startswith("baby") or ident.lower().endswith(("cub", "puppy", "kitten", "piglet", "duckling", "chick", "foal", "calf", "fawn", "cygnet", "bunny")) else f"Baby {ident.lower()}"
        nm = _title_case(nm)
        return {"thumb": (BABY_US[k], nm.upper()), "title": f"{nm} {_title_case(BABY_US[k])} 🐾"}
    if kind == "mood":
        e = MOOD[_season(day)]
        return {"thumb": e[0], "title": e[1]} if ko else {"thumb": e[2], "title": e[3]}
    if kind == "netflix" and ident:
        return ({"thumb": ("넷플릭스 1위", ident), "title": f"넷플릭스 한국 1위 《{ident}》 어떤 작품일까?"} if ko else
                {"thumb": ("#1 ON NETFLIX", ident.upper()), "title": f"#1 on Netflix: What Is {ident}?"})
    if kind == "books" and ident:
        return ({"thumb": ("1분 만에 아는 척", ident), "title": f"베스트셀러 《{ident}》 1분 만에 아는 척하기"} if ko else
                {"thumb": ("BESTSELLER IN 60 SEC", ident.upper()), "title": f"{ident}: The Bestseller in Under a Minute"})
    if kind == "trip" and ident:
        return ({"thumb": ("주말에 가기 좋은", ident), "title": f"주말에 가기 좋은 서울 {ident}"} if ko else
                {"thumb": ("WEEKEND TRIP FROM LA", ident.upper()), "title": f"{ident}: An Easy Weekend Trip from LA"})
    if kind in ("law", "skin", "ai") and ident:   # 형 12/20 화요일 법·세금 / 수요일 피부 상식 / AI 지식: 표지 제목 그대로 (날짜·요일 없이)
        top = {("law", True): "바뀌는 법과 세금", ("law", False): "NEW RULES", ("skin", True): "피부 좋아지는 상식", ("skin", False): "SKIN SMARTS", ("ai", True): "오늘의 AI 지식", ("ai", False): "TODAY IN AI"}[(kind, ko)]
        return {"thumb": (top, ident if ko else ident.upper()), "title": f"{ident} | {top}" if ko else f"{_title_case(ident)} | {top.title()}"}
    if kind == "news":
        return ({"thumb": ("이번 주", "좋은 뉴스 3가지"), "title": "마음 따뜻해지는 이번 주 좋은 뉴스 3가지"} if ko else
                {"thumb": ("3 GOOD NEWS", "STORIES"), "title": "3 Good News Stories to Brighten Your Week"})
    return None


# ---------------------------------------------------------------- 주인공 찾기
def ident_from_data(kind, d):
    """영상 만들 때 (reel_data) — 섬네일용."""
    c = d.get("c") or {}
    if kind in ("dessert", "dish", "city"): return d.get("key") or ""
    if kind in ("baby", "puppy"): return c.get("name") or d.get("animal") or ""
    if kind == "facts": return _fact_en(c.get("name") or "")
    if kind in ("netflix", "books"): return c.get("title") or ""
    if kind == "trip": return (d.get("spot") or {}).get("name") or ""
    if kind in ("law", "skin", "ai"): return d.get("hook") or ""
    return ""


def ident_from_post(kind, meta):
    """올릴 때 (out/*-latest.json) — 유튜브 제목용. 섬네일과 같은 주인공이 나오게."""
    cap = meta.get("caption") or ""
    first = next((l.strip() for l in cap.splitlines() if l.strip()), "")
    if kind in ("dessert", "dish", "city"):
        if meta.get("key"): return meta["key"]
        nm = (meta.get("title") or "").strip()
        return _key_by_name(kind, nm)
    if kind in ("baby", "puppy"):
        return re.sub(r"\s*[^\w\s)]+$", "", first.split(":", 1)[1]).strip() if ":" in first else ""
    if kind == "facts":
        nm = re.sub(r"^[^\w가-힣]+", "", first.split(":", 1)[0]).strip() if ":" in first else ""
        return _fact_en(nm)
    if kind in ("netflix", "books"):
        m = re.search(r"《(.+?)》", first)
        if m: return m.group(1).strip()
        if ":" in first:
            t = first.split(":", 1)[1].strip()
            return re.split(r"\s+by\s+", t)[0].strip() if kind == "books" else t
        return ""
    if kind in ("law", "skin", "ai"):   # 캡션 첫 줄 = "시리즈: 제목 이모지"
        return re.sub(r"\s*[^\w\s)?!.,%]+$", "", first.split(":", 1)[1]).strip() if ":" in first else ""
    if kind == "trip":
        if ":" in first: return re.sub(r"\s*\(.*$", "", first.split(":", 1)[1]).strip()
    return ""


def _fact_en(nm):
    """동물 상식: 한국어·영어 이름 → FACT 표의 영어 이름."""
    if not nm: return ""
    try:
        import facts
        for f in facts.FACTS:
            if nm.lower() in (f[1].lower(), f[2].lower()): return f[1]
    except Exception:
        pass
    return nm


def _fact_name(en, ko):
    try:
        import facts
        f = next((f for f in facts.FACTS if f[1].lower() == en.lower()), None)
        return (f[2] if ko else f[1]) if f else ""
    except Exception:
        return ""


def _key_by_name(kind, nm):
    import json, os
    root = os.path.dirname(os.path.abspath(__file__))
    try:
        if kind in ("dessert", "dish"):
            d = json.load(open(os.path.join(root, "data", "desserts.json" if kind == "dessert" else "dishes.json"), encoding="utf-8"))
            return next((k for k, v in d.items() if isinstance(v, dict) and nm in (v.get("ko"), v.get("en"))), "")
        c = json.load(open(os.path.join(root, "data", "cities.json"), encoding="utf-8"))
        for r in ("kr", "us"):
            for k, v in (c.get(r) or {}).items():
                if nm in (v.get("name_ko"), v.get("name_en")): return k
    except Exception:
        pass
    return ""
