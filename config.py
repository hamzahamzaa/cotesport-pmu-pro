"""إعدادات البرنامج: تُقرأ من ملف .env مع قيم افتراضية معقولة."""
import os

from dotenv import load_dotenv

load_dotenv()


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_int_list(name: str, default: list) -> list:
    """يقرأ قائمة أرقام مفصولة بفواصل أو فواصل منقوطة من متغير بيئة."""
    raw = os.getenv(name)
    if not raw:
        return list(default)
    try:
        return [int(x) for x in raw.replace(";", ",").split(",") if x.strip()]
    except ValueError:
        return list(default)


# ---------------------------------------------------------------------- #
# مفتاح API-Football (api-sports.io)
# ---------------------------------------------------------------------- #
API_FOOTBALL_KEY: str = (os.getenv("API_FOOTBALL_KEY") or "").strip()
API_BASE_URL: str = (os.getenv("API_BASE_URL") or "https://v3.football.api-sports.io").strip()

# ---------------------------------------------------------------------- #
# اقتصاد الطلبات (الخطة المجانية: 100 طلب/يوم و10 طلبات/دقيقة)
# ---------------------------------------------------------------------- #
REQUEST_INTERVAL: float = _get_float("REQUEST_INTERVAL", 6.5)
REQUEST_TIMEOUT: int = _get_int("REQUEST_TIMEOUT", 20)
DAILY_REQUEST_LIMIT: int = _get_int("DAILY_REQUEST_LIMIT", 100)
RATE_LIMIT_WAIT: int = _get_int("RATE_LIMIT_WAIT", 65)

# ---------------------------------------------------------------------- #
# محرك القرار
# ---------------------------------------------------------------------- #
MIN_CONFIDENCE: float = _get_float("MIN_CONFIDENCE", 0.65)
MAX_MATCHES: int = _get_int("MAX_MATCHES", 15)     # أقصى عدد توصيات معروضة
MAX_ANALYZE: int = _get_int("MAX_ANALYZE", 45)     # أقصى عدد مباريات نحلّلها (اقتصاد الطلبات)
MAX_GOALS: int = _get_int("MAX_GOALS", 10)
HOME_ADVANTAGE: float = _get_float("HOME_ADVANTAGE", 1.15)

# وزن توقعات API-Football مقابل نموذج بواسون عند دمجهما (0..1)
API_WEIGHT: float = _get_float("API_WEIGHT", 0.55)

# ---------------------------------------------------------------------- #
# دوريات الأولوية (معرّفات API-Football) — مرتّبة من الأهم إلى الأقل
# ---------------------------------------------------------------------- #
_DEFAULT_PRIORITY_LEAGUES = [
    # --- الدوريات الخمس الكبرى --- #
    39,   # Premier League (إنجلترا)
    140,  # La Liga (إسبانيا)
    135,  # Serie A (إيطاليا)
    78,   # Bundesliga (ألمانيا)
    61,   # Ligue 1 (فرنسا)
    # --- المسابقات الأوروبية --- #
    2,    # UEFA Champions League
    3,    # UEFA Europa League
    848,  # UEFA Europa Conference League
    # --- الدرجات الثانية الكبرى --- #
    40,   # Championship (إنجلترا)
    141,  # Segunda División (إسبانيا)
    136,  # Serie B (إيطاليا)
    79,   # 2. Bundesliga (ألمانيا)
    62,   # Ligue 2 (فرنسا)
    # --- دوريات أوروبية أخرى (الدرجة الأولى) --- #
    88,   # Eredivisie (هولندا)
    94,   # Primeira Liga (البرتغال)
    203,  # Süper Lig (تركيا)
    144,  # Jupiler Pro League (بلجيكا)
    179,  # Premiership (إسكتلندا)
    218,  # Bundesliga (النمسا)
    207,  # Super League (سويسرا)
    235,  # Premier League (روسيا)
    333,  # Premier League (أوكرانيا)
    106,  # Ekstraklasa (بولندا)
    345,  # Czech Liga (التشيك)
    119,  # Superliga (الدنمارك)
    103,  # Eliteserien (النرويج)
    113,  # Allsvenskan (السويد)
    286,  # Super Liga (صربيا)
    290,  # Persian Gulf Pro League (إيران)
    # --- درجات ثانية أوروبية إضافية --- #
    89,   # Eerste Divisie (هولندا)
    204,  # 1. Lig (تركيا)
    145,  # Challenger Pro League (بلجيكا)
    180,  # Championship (إسكتلندا)
    # --- الدوريات العربية --- #
    200,  # Botola Pro (المغرب)
    201,  # Botola 2 (المغرب)
    307,  # Saudi Pro League (السعودية)
    233,  # Egypt Premier League (مصر)
    202,  # Ligue 1 (تونس)
    186,  # Ligue 1 (الجزائر)
    305,  # Stars League (قطر)
    301,  # Pro League (الإمارات)
    # --- المنتخبات والتصفيات --- #
    1,    # World Cup
    4,    # Euro Championship
    960,  # Euro Championship - Qualification
    5,    # UEFA Nations League
    6,    # Africa Cup of Nations
    36,   # Africa Cup of Nations - Qualification
    9,    # Copa America
    10,   # Friendlies (المنتخبات)
    7,    # Asian Cup
    35,   # Asian Cup - Qualification
    29,   # World Cup - Qualification Africa
    30,   # World Cup - Qualification Asia
    31,   # World Cup - Qualification CONCACAF
    32,   # World Cup - Qualification Europe
    33,   # World Cup - Qualification Oceania
    34,   # World Cup - Qualification South America
    37,   # World Cup - Qualification Play-offs
    860,  # Arab Cup
    25,   # Gulf Cup of Nations
    38,   # UEFA U21 Championship
    850,  # UEFA U21 Championship - Qualification
    480,  # Olympics Men
    15,   # FIFA Club World Cup
    # --- كؤوس قارية --- #
    13,   # CONMEBOL Libertadores
    11,   # CONMEBOL Sudamericana
    12,   # CAF Champions League
    20,   # CAF Confederation Cup
    17,   # AFC Champions League Elite
    18,   # AFC Champions League Two
    16,   # CONCACAF Champions League
    536,  # CONCACAF Nations League
    # --- الأمريكتان وآسيا (الدرجات الأولى) --- #
    71,   # Serie A (البرازيل)
    128,  # Liga Profesional Argentina (الأرجنتين)
    253,  # Major League Soccer (أمريكا)
    262,  # Liga MX (المكسيك)
    98,   # J1 League (اليابان)
]
PRIORITY_LEAGUES: list = _get_int_list("PRIORITY_LEAGUES", _DEFAULT_PRIORITY_LEAGUES)

# مكان تخزين الردود مؤقتاً لتقليل عدد الطلبات
CACHE_DIR: str = (os.getenv("CACHE_DIR") or ".cache").strip()
