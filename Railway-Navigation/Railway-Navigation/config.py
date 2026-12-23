import os

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        """Fallback .env reader if python-dotenv is not installed."""
        if not dotenv_path or not os.path.exists(dotenv_path):
            return False
        with open(dotenv_path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                cleaned = line.strip()
                if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
                    continue
                key, value = cleaned.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True

# Anchor all project paths to the repository root
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
DB_PATH = os.path.join(BASE_DIR, "railway.db")
EXPORTS_DIR = os.path.join(BASE_DIR, "exports")

load_dotenv(dotenv_path=ENV_PATH)

API_KEY = os.getenv("RAILRADAR_API_KEY", "").strip()
BASE_URL = "https://api.railradar.in"
REQUEST_TIMEOUT = 15  # seconds

# Tiered cache durations (in minutes) to minimize paid API requests
CACHE_TTL_MINUTES = {
    "directory": 60 * 24 * 30,     # 30 days (full train & station lists)
    "schedule": 60 * 24 * 7,       # 7 days (static train timetable)
    "coaches": 60 * 24 * 7,        # 7 days (coach layout & platform position)
    "station_trains": 60 * 24 * 7, # 7 days (full station timetable)
    "between": 60 * 12,            # 12 hours (static trains between stations)
    "delay_report": 60 * 12,       # 12 hours (historical punctuality report)
    "journey_plan": 60 * 12,       # 12 hours (multi-stop itinerary)
    "lookup": 60 * 24 * 7,         # 7 days (fallback online search)
    "live_train": 3,               # 3 minutes cooldown (bypass with Force Refresh)
    "station_live": 3,             # 3 minutes cooldown (bypass with Force Refresh)
    "exceptions": 10,              # 10 minutes (cancellations & diversions)
    "pnr": 3,                      # 3 minutes cooldown (PNR status)
}

# Built-in major Indian stations with city tags: (Code, Station Name, City / Search Keywords)
# Allows typing full city names like "Mumbai", "Delhi", "Pune", "Goa", "Bengaluru"
# and picking the exact station with 0 API calls even before syncing the full directory.
BUILTIN_STATION_CATALOG = [
    # Mumbai
    ("CSMT", "Chhatrapati Shivaji Maharaj T", "Mumbai, Bombay, Maharashtra"),
    ("MMCT", "Mumbai Central", "Mumbai, Bombay, Maharashtra"),
    ("LTT", "Lokmanya Tilak Terminus", "Mumbai, Kurla, Bombay, Maharashtra"),
    ("BDTS", "Bandra Terminus", "Mumbai, Bandra, Bombay, Maharashtra"),
    ("DR", "Dadar", "Mumbai, Bombay, Maharashtra"),
    ("TNA", "Thane", "Mumbai, Thane, Maharashtra"),
    ("KYN", "Kalyan Jn", "Mumbai, Kalyan, Maharashtra"),
    ("PNVL", "Panvel", "Mumbai, Navi Mumbai, Maharashtra"),
    ("BVI", "Borivali", "Mumbai, Maharashtra"),
    # Pune & Maharashtra
    ("PUNE", "Pune Jn", "Pune, Maharashtra"),
    ("SVJR", "Shivajinagar", "Pune, Maharashtra"),
    ("CCH", "Chinchwad", "Pune, Pimpri, Maharashtra"),
    ("LNL", "Lonavala", "Lonavala, Pune, Maharashtra"),
    ("NGP", "Nagpur Jn", "Nagpur, Maharashtra"),
    ("SUR", "Solapur Jn", "Solapur, Maharashtra"),
    ("KOP", "C Shahumaharaj T Kolhapur", "Kolhapur, Maharashtra"),
    ("NK", "Nashik Road", "Nashik, Nasik, Maharashtra"),
    ("AWB", "Chhatrapati Sambhajinagar", "Aurangabad, Sambhajinagar, Maharashtra"),
    ("BSL", "Bhusaval Jn", "Bhusaval, Maharashtra"),
    ("DD", "Daund Jn", "Daund, Pune, Maharashtra"),
    # Delhi NCR
    ("NDLS", "New Delhi", "Delhi, New Delhi, NCR"),
    ("DLI", "Old Delhi Jn", "Delhi, Old Delhi, NCR"),
    ("NZM", "Hazrat Nizamuddin", "Delhi, Nizamuddin, New Delhi, NCR"),
    ("ANVT", "Anand Vihar Terminal", "Delhi, Anand Vihar, NCR"),
    ("DEE", "Delhi Sarai Rohilla", "Delhi, NCR"),
    ("DEC", "Delhi Cantt", "Delhi, NCR"),
    ("GZB", "Ghaziabad", "Delhi, Ghaziabad, NCR"),
    # Kolkata & West Bengal
    ("HWH", "Howrah Jn", "Kolkata, Calcutta, Howrah, West Bengal"),
    ("SDAH", "Sealdah", "Kolkata, Calcutta, West Bengal"),
    ("KOAA", "Kolkata Chitpur", "Kolkata, Calcutta, West Bengal"),
    ("SHM", "Shalimar", "Kolkata, Calcutta, Howrah, West Bengal"),
    ("SRC", "Santragachi Jn", "Kolkata, Howrah, West Bengal"),
    ("NJP", "New Jalpaiguri", "Siliguri, Darjeeling, West Bengal"),
    # Chennai & Tamil Nadu
    ("MAS", "Mgr Chennai Central", "Chennai, Madras, Tamil Nadu"),
    ("MS", "Chennai Egmore", "Chennai, Madras, Tamil Nadu"),
    ("TBM", "Tambaram", "Chennai, Tamil Nadu"),
    ("CBE", "Coimbatore Jn", "Coimbatore, Tamil Nadu"),
    ("MDU", "Madurai Jn", "Madurai, Tamil Nadu"),
    ("TPJ", "Tiruchchirappalli Jn", "Trichy, Tiruchirappalli, Tamil Nadu"),
    # Bengaluru & Karnataka
    ("SBC", "Ksr Bengaluru City Jn", "Bengaluru, Bangalore, Karnataka"),
    ("YPR", "Yesvantpur Jn", "Bengaluru, Bangalore, Karnataka"),
    ("SMVB", "Smvt Bengaluru", "Bengaluru, Bangalore, Karnataka"),
    ("BNC", "Bengaluru Cantt", "Bengaluru, Bangalore, Karnataka"),
    ("KJM", "Krishnarajapuram", "Bengaluru, Bangalore, Karnataka"),
    ("MYS", "Mysuru Jn", "Mysuru, Mysore, Karnataka"),
    ("UBL", "Sss Hubballi Jn", "Hubballi, Hubli, Karnataka"),
    ("MAJN", "Mangaluru Jn", "Mangaluru, Mangalore, Karnataka"),
    # Hyderabad & Telangana / Andhra
    ("SC", "Secunderabad Jn", "Hyderabad, Secunderabad, Telangana"),
    ("HYB", "Hyderabad Deccan Nampally", "Hyderabad, Telangana"),
    ("KCG", "Kacheguda", "Hyderabad, Telangana"),
    ("LPI", "Lingampalli", "Hyderabad, Telangana"),
    ("BZA", "Vijayawada Jn", "Vijayawada, Andhra Pradesh"),
    ("VSKP", "Visakhapatnam", "Visakhapatnam, Vizag, Andhra Pradesh"),
    ("TPTY", "Tirupati", "Tirupati, Andhra Pradesh"),
    # Gujarat
    ("ADI", "Ahmedabad Jn", "Ahmedabad, Gujarat"),
    ("SBIB", "Sabarmati BG", "Ahmedabad, Gujarat"),
    ("BRC", "Vadodara Jn", "Vadodara, Baroda, Gujarat"),
    ("ST", "Surat", "Surat, Gujarat"),
    ("RJT", "Rajkot Jn", "Rajkot, Gujarat"),
    # Rajasthan
    ("JP", "Jaipur Jn", "Jaipur, Rajasthan"),
    ("GADJ", "Gandhinagar Jaipur", "Jaipur, Rajasthan"),
    ("KOTA", "Kota Jn", "Kota, Rajasthan"),
    ("JU", "Jodhpur Jn", "Jodhpur, Rajasthan"),
    ("UDZ", "Udaipur City", "Udaipur, Rajasthan"),
    ("AII", "Ajmer Jn", "Ajmer, Rajasthan"),
    # Uttar Pradesh & Bihar
    ("LKO", "Lucknow Charbagh Nr", "Lucknow, Uttar Pradesh"),
    ("LJN", "Lucknow Junction Ne", "Lucknow, Uttar Pradesh"),
    ("CNB", "Kanpur Central", "Kanpur, Uttar Pradesh"),
    ("PRYJ", "Prayagraj Jn", "Prayagraj, Allahabad, Uttar Pradesh"),
    ("BSB", "Varanasi Jn", "Varanasi, Banaras, Kashi, Uttar Pradesh"),
    ("DDU", "Pt Deen Dayal Upadhyaya Jn", "Mughalsarai, Varanasi, Uttar Pradesh"),
    ("AGC", "Agra Cantt", "Agra, Uttar Pradesh"),
    ("GKP", "Gorakhpur Jn", "Gorakhpur, Uttar Pradesh"),
    ("PNBE", "Patna Jn", "Patna, Bihar"),
    ("RJPB", "Rajendra Nagar Terminal", "Patna, Bihar"),
    ("DNR", "Danapur", "Patna, Bihar"),
    # Madhya Pradesh
    ("BPL", "Bhopal Jn", "Bhopal, Madhya Pradesh"),
    ("RKMP", "Rani Kamlapati", "Bhopal, Habibganj, Madhya Pradesh"),
    ("INDB", "Indore Jn", "Indore, Madhya Pradesh"),
    ("UJN", "Ujjain Jn", "Ujjain, Madhya Pradesh"),
    ("RTM", "Ratlam Jn", "Ratlam, Madhya Pradesh"),
    ("GWL", "Gwalior Jn", "Gwalior, Madhya Pradesh"),
    ("JBP", "Jabalpur", "Jabalpur, Madhya Pradesh"),
    ("VGLJ", "Virangana Lakshmibai Jhansi", "Jhansi, Uttar Pradesh"),
    # Goa, Kerala, Odisha, North & East
    ("MAO", "Madgaon Jn", "Goa, Madgaon, Margao"),
    ("VSG", "Vasco Da Gama", "Goa, Vasco"),
    ("THVM", "Thivim", "Goa, North Goa"),
    ("ERS", "Ernakulam Jn", "Kochi, Cochin, Ernakulam, Kerala"),
    ("ERN", "Ernakulam Town", "Kochi, Cochin, Ernakulam, Kerala"),
    ("TVC", "Thiruvananthapuram Central", "Trivandrum, Thiruvananthapuram, Kerala"),
    ("CLT", "Kozhikode", "Kozhikode, Calicut, Kerala"),
    ("BBS", "Bhubaneswar", "Bhubaneswar, Odisha"),
    ("PURI", "Puri", "Puri, Odisha"),
    ("GHY", "Guwahati", "Guwahati, Assam"),
    ("ASR", "Amritsar Jn", "Amritsar, Punjab"),
    ("CDG", "Chandigarh", "Chandigarh"),
    ("JAT", "Jammu Tawi", "Jammu, Jammu & Kashmir"),
    ("SVDK", "S M V D Katra", "Katra, Vaishno Devi, Jammu & Kashmir"),
    ("DDN", "Dehradun", "Dehradun, Uttarakhand"),
    ("HW", "Haridwar Jn", "Haridwar, Uttarakhand"),
]

BUILTIN_STATIONS = {code: name for code, name, _ in BUILTIN_STATION_CATALOG}
