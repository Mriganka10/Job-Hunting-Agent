"""Job locations: Indian cities by state, Anywhere in India, Remote, and abroad.

The Locations picker on the dashboard offers these places. A chosen place is
stored as a short value without commas, because the profile keeps locations
as a comma-separated list:

    "Kolkata"                     an Indian city
    "Aurangabad (Maharashtra)"    an Indian city whose name exists in two states
    "West Bengal"                 anywhere in one state
    "India"                       anywhere in India
    "Remote"                      remote jobs
    "Germany"                     anywhere in a country
    "London (United Kingdom)"     a city abroad

``resolve`` turns any stored value, including older free-typed ones such as
"Bangalore" or "Gurgaon", into a ``Place`` that the job sources and the
location match use.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

# 28 states and 8 union territories, each with its cities (state capital first,
# then the larger cities and district headquarters people search jobs in).
INDIA: dict[str, tuple[str, ...]] = {
    "Andhra Pradesh": ("Amaravati", "Visakhapatnam", "Vijayawada", "Guntur", "Nellore", "Kurnool", "Tirupati",
                       "Kakinada", "Rajahmundry", "Kadapa", "Anantapur", "Eluru", "Ongole", "Srikakulam",
                       "Vizianagaram", "Chittoor", "Machilipatnam", "Bhimavaram", "Tenali", "Proddatur"),
    "Arunachal Pradesh": ("Itanagar", "Naharlagun", "Pasighat", "Tawang", "Ziro", "Bomdila", "Tezu", "Aalo"),
    "Assam": ("Guwahati", "Dispur", "Silchar", "Dibrugarh", "Jorhat", "Nagaon", "Tinsukia", "Tezpur", "Bongaigaon",
              "Dhubri", "Diphu", "North Lakhimpur", "Karimganj", "Sivasagar", "Goalpara", "Barpeta"),
    "Bihar": ("Patna", "Gaya", "Bhagalpur", "Muzaffarpur", "Darbhanga", "Purnia", "Arrah", "Begusarai", "Katihar",
              "Munger", "Chhapra", "Bihar Sharif", "Hajipur", "Sasaram", "Dehri", "Siwan", "Motihari", "Bettiah",
              "Samastipur", "Kishanganj", "Aurangabad", "Buxar", "Nalanda"),
    "Chhattisgarh": ("Raipur", "Bhilai", "Durg", "Bilaspur", "Korba", "Rajnandgaon", "Raigarh", "Jagdalpur",
                     "Ambikapur", "Dhamtari", "Naya Raipur"),
    "Goa": ("Panaji", "Margao", "Vasco da Gama", "Mapusa", "Ponda", "Porvorim", "Verna"),
    "Gujarat": ("Gandhinagar", "Ahmedabad", "Surat", "Vadodara", "Rajkot", "Bhavnagar", "Jamnagar", "Junagadh",
                "Anand", "Nadiad", "Navsari", "Morbi", "Mehsana", "Bharuch", "Vapi", "Valsad", "Gandhidham",
                "Bhuj", "Porbandar", "Palanpur", "Ankleshwar", "Godhra", "Surendranagar", "Amreli", "Dahod",
                "GIFT City", "Sanand", "Halol", "Dholera"),
    "Haryana": ("Gurugram", "Faridabad", "Panipat", "Ambala", "Yamunanagar", "Rohtak", "Hisar",
                "Karnal", "Sonipat", "Panchkula", "Bhiwani", "Sirsa", "Bahadurgarh", "Jind", "Thanesar",
                "Kaithal", "Rewari", "Palwal", "Manesar", "Kurukshetra", "Dharuhera"),
    "Himachal Pradesh": ("Shimla", "Dharamshala", "Solan", "Mandi", "Baddi", "Kullu", "Manali", "Hamirpur",
                         "Una", "Bilaspur", "Chamba", "Nahan", "Palampur", "Kangra", "Parwanoo"),
    "Jharkhand": ("Ranchi", "Jamshedpur", "Dhanbad", "Bokaro Steel City", "Deoghar", "Hazaribagh", "Giridih",
                  "Ramgarh", "Phusro", "Medininagar", "Chaibasa", "Dumka"),
    "Karnataka": ("Bengaluru", "Mysuru", "Mangaluru", "Hubballi", "Dharwad", "Belagavi", "Kalaburagi",
                  "Davanagere", "Ballari", "Vijayapura", "Shivamogga", "Tumakuru", "Udupi", "Manipal",
                  "Raichur", "Bidar", "Hosapete", "Hassan", "Mandya", "Chitradurga", "Kolar", "Chikkamagaluru",
                  "Karwar", "Bagalkot", "Gadag"),
    "Kerala": ("Thiruvananthapuram", "Kochi", "Kozhikode", "Thrissur", "Kollam", "Kannur", "Alappuzha",
               "Palakkad", "Kottayam", "Malappuram", "Kasaragod", "Pathanamthitta", "Idukki", "Wayanad",
               "Kakkanad", "Technopark"),
    "Madhya Pradesh": ("Bhopal", "Indore", "Jabalpur", "Gwalior", "Ujjain", "Sagar", "Dewas", "Satna", "Ratlam",
                       "Rewa", "Murwara", "Singrauli", "Burhanpur", "Khandwa", "Bhind", "Chhindwara", "Guna",
                       "Shivpuri", "Vidisha", "Pithampur", "Mandideep", "Neemuch", "Hoshangabad"),
    "Maharashtra": ("Mumbai", "Pune", "Nagpur", "Thane", "Navi Mumbai", "Nashik", "Aurangabad", "Solapur",
                    "Kolhapur", "Amravati", "Nanded", "Sangli", "Jalgaon", "Akola", "Latur", "Dhule",
                    "Ahmednagar", "Chandrapur", "Parbhani", "Ichalkaranji", "Satara", "Ratnagiri", "Kalyan",
                    "Dombivli", "Vasai-Virar", "Bhiwandi", "Panvel", "Pimpri-Chinchwad", "Hinjewadi", "Wardha",
                    "Yavatmal", "Gondia", "Baramati", "Lonavala", "Chakan", "Talegaon"),
    "Manipur": ("Imphal", "Thoubal", "Bishnupur", "Churachandpur", "Kakching", "Ukhrul"),
    "Meghalaya": ("Shillong", "Tura", "Jowai", "Nongstoin", "Baghmara"),
    "Mizoram": ("Aizawl", "Lunglei", "Champhai", "Serchhip", "Kolasib"),
    "Nagaland": ("Kohima", "Dimapur", "Mokokchung", "Tuensang", "Wokha", "Zunheboto"),
    "Odisha": ("Bhubaneswar", "Cuttack", "Rourkela", "Berhampur", "Sambalpur", "Puri", "Balasore", "Bhadrak",
               "Baripada", "Jharsuguda", "Angul", "Jeypore", "Bargarh", "Paradip", "Rayagada", "Kendrapara",
               "Dhenkanal", "Talcher", "Koraput"),
    "Punjab": ("Mohali", "Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda", "Pathankot", "Hoshiarpur",
               "Batala", "Moga", "Abohar", "Malerkotla", "Khanna", "Phagwara", "Muktsar", "Barnala", "Rajpura",
               "Firozpur", "Kapurthala", "Zirakpur", "Sangrur", "Fazilka"),
    "Rajasthan": ("Jaipur", "Jodhpur", "Udaipur", "Kota", "Ajmer", "Bikaner", "Bhilwara", "Alwar", "Bharatpur",
                  "Sikar", "Sri Ganganagar", "Pali", "Tonk", "Kishangarh", "Beawar", "Hanumangarh", "Bhiwadi",
                  "Neemrana", "Chittorgarh", "Jhunjhunu", "Barmer", "Jaisalmer", "Banswara", "Nagaur",
                  "Dungarpur", "Sawai Madhopur"),
    "Sikkim": ("Gangtok", "Namchi", "Gyalshing", "Mangan", "Rangpo", "Singtam"),
    "Tamil Nadu": ("Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem", "Tiruppur", "Erode",
                   "Vellore", "Tirunelveli", "Thoothukudi", "Thanjavur", "Dindigul", "Hosur", "Nagercoil",
                   "Kanchipuram", "Karur", "Cuddalore", "Kumbakonam", "Sivakasi", "Pollachi", "Rajapalayam",
                   "Namakkal", "Krishnagiri", "Ooty", "Sriperumbudur", "Chengalpattu", "Pudukkottai",
                   "Tiruvannamalai", "Villupuram", "Ambattur", "Oragadam"),
    "Telangana": ("Hyderabad", "Secunderabad", "Warangal", "Nizamabad", "Karimnagar", "Khammam", "Ramagundam",
                  "Mahbubnagar", "Nalgonda", "Adilabad", "Suryapet", "Siddipet", "Miryalaguda", "Sangareddy",
                  "Gachibowli", "HITEC City", "Kondapur", "Madhapur"),
    "Tripura": ("Agartala", "Udaipur", "Dharmanagar", "Kailasahar", "Belonia", "Ambassa"),
    "Uttar Pradesh": ("Lucknow", "Noida", "Greater Noida", "Ghaziabad", "Kanpur", "Agra", "Varanasi", "Prayagraj",
                      "Meerut", "Bareilly", "Aligarh", "Moradabad", "Saharanpur", "Gorakhpur", "Jhansi",
                      "Firozabad", "Ayodhya", "Mathura", "Muzaffarnagar", "Shahjahanpur", "Rampur", "Etawah",
                      "Mirzapur", "Bulandshahr", "Sambhal", "Amroha", "Hardoi", "Fatehpur", "Raebareli",
                      "Sitapur", "Bahraich", "Unnao", "Jaunpur", "Lakhimpur", "Hapur", "Hamirpur", "Azamgarh",
                      "Basti", "Ballia", "Deoria", "Sultanpur"),
    "Uttarakhand": ("Dehradun", "Haridwar", "Roorkee", "Haldwani", "Rudrapur", "Kashipur", "Rishikesh",
                    "Nainital", "Mussoorie", "Pithoragarh", "Almora", "Kotdwar", "Pantnagar", "Sitarganj"),
    "West Bengal": ("Kolkata", "Howrah", "Salt Lake City", "New Town", "Durgapur", "Asansol", "Siliguri",
                    "Kharagpur", "Haldia", "Bardhaman", "Malda", "Baharampur", "Krishnanagar", "Barasat",
                    "Barrackpore", "Hooghly", "Serampore", "Chandannagar", "Bankura", "Purulia", "Midnapore",
                    "Jalpaiguri", "Cooch Behar", "Darjeeling", "Raiganj", "Balurghat", "Bolpur",
                    "Kalyani", "Habra", "Tamluk", "Contai", "Alipurduar", "Rajarhat", "Dum Dum"),
    # Union territories
    "Andaman and Nicobar Islands": ("Port Blair", "Car Nicobar", "Mayabunder", "Diglipur"),
    "Chandigarh": ("Chandigarh",),
    "Dadra and Nagar Haveli and Daman and Diu": ("Daman", "Diu", "Silvassa"),
    "Delhi": ("New Delhi", "Delhi", "Dwarka", "Rohini", "Saket", "Okhla", "Nehru Place", "Connaught Place",
              "Janakpuri", "Pitampura", "Narela"),
    "Jammu and Kashmir": ("Srinagar", "Jammu", "Anantnag", "Baramulla", "Udhampur", "Kathua", "Sopore",
                          "Kupwara", "Pulwama", "Rajouri"),
    "Ladakh": ("Leh", "Kargil"),
    "Lakshadweep": ("Kavaratti", "Agatti", "Minicoy"),
    "Puducherry": ("Puducherry", "Karaikal", "Mahe", "Yanam"),
}

UNION_TERRITORIES = frozenset({
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
})

# Older or local names people type, mapped to the name used above.
CITY_ALIASES: dict[str, str] = {
    "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "gurgaon": "Gurugram", "bombay": "Mumbai",
    "calcutta": "Kolkata", "madras": "Chennai", "cochin": "Kochi", "ernakulam": "Kochi",
    "trivandrum": "Thiruvananthapuram", "mysore": "Mysuru", "mangalore": "Mangaluru", "hubli": "Hubballi",
    "belgaum": "Belagavi", "gulbarga": "Kalaburagi", "bellary": "Ballari", "bijapur": "Vijayapura",
    "shimoga": "Shivamogga", "tumkur": "Tumakuru", "baroda": "Vadodara", "vizag": "Visakhapatnam",
    "allahabad": "Prayagraj", "trichy": "Tiruchirappalli", "tiruchi": "Tiruchirappalli", "pondicherry": "Puducherry",
    "calicut": "Kozhikode", "trichur": "Thrissur", "quilon": "Kollam", "alleppey": "Alappuzha",
    "cannanore": "Kannur", "tuticorin": "Thoothukudi", "tanjore": "Thanjavur", "benares": "Varanasi",
    "banaras": "Varanasi", "kashi": "Varanasi", "faizabad": "Ayodhya", "poona": "Pune", "new bombay": "Navi Mumbai",
    "salt lake": "Salt Lake City", "bidhannagar": "Salt Lake City", "berhampore": "Baharampur",
    "burdwan": "Bardhaman", "kharagpur": "Kharagpur", "medinipur": "Midnapore", "cuttack": "Cuttack",
    "brahmapur": "Berhampur", "ganjam": "Berhampur", "orissa": "Odisha", "pimpri": "Pimpri-Chinchwad",
    "chinchwad": "Pimpri-Chinchwad", "hitech city": "HITEC City", "hi-tech city": "HITEC City",
    "delhi ncr": "Delhi", "ncr": "Delhi", "new delhi": "New Delhi", "secunderabad": "Secunderabad",
    "dharamsala": "Dharamshala", "simla": "Shimla", "jalandhar": "Jalandhar", "jullundur": "Jalandhar",
    "sas nagar": "Mohali", "ludhiana": "Ludhiana", "gauhati": "Guwahati", "jamshedpur": "Jamshedpur",
    "tatanagar": "Jamshedpur", "bokaro": "Bokaro Steel City", "daltonganj": "Medininagar",
    "panjim": "Panaji", "madgaon": "Margao", "kalyan-dombivli": "Kalyan", "vasai": "Vasai-Virar",
    "virar": "Vasai-Virar", "greater noida west": "Greater Noida", "noida extension": "Greater Noida",
    "kanpur nagar": "Kanpur", "lucknow": "Lucknow", "ooty": "Ooty", "udhagamandalam": "Ooty",
    "kochi": "Kochi", "technopark": "Technopark", "infopark": "Kakkanad",
}

STATE_ALIASES: dict[str, str] = {
    "wb": "West Bengal", "w.b.": "West Bengal", "up": "Uttar Pradesh", "u.p.": "Uttar Pradesh",
    "mp": "Madhya Pradesh", "m.p.": "Madhya Pradesh", "tn": "Tamil Nadu", "ap": "Andhra Pradesh",
    "hp": "Himachal Pradesh", "j&k": "Jammu and Kashmir", "jk": "Jammu and Kashmir", "orissa": "Odisha",
    "uttaranchal": "Uttarakhand", "pondicherry": "Puducherry", "nct of delhi": "Delhi", "new delhi": "Delhi",
    "national capital territory of delhi": "Delhi", "andaman": "Andaman and Nicobar Islands",
}

# Countries (ISO 3166 alpha-2 code, name). Every UN member state plus a few
# territories with large job markets.
COUNTRIES: tuple[tuple[str, str], ...] = (
    ("AF", "Afghanistan"), ("AL", "Albania"), ("DZ", "Algeria"), ("AD", "Andorra"), ("AO", "Angola"),
    ("AG", "Antigua and Barbuda"), ("AR", "Argentina"), ("AM", "Armenia"), ("AU", "Australia"), ("AT", "Austria"),
    ("AZ", "Azerbaijan"), ("BS", "Bahamas"), ("BH", "Bahrain"), ("BD", "Bangladesh"), ("BB", "Barbados"),
    ("BY", "Belarus"), ("BE", "Belgium"), ("BZ", "Belize"), ("BJ", "Benin"), ("BT", "Bhutan"), ("BO", "Bolivia"),
    ("BA", "Bosnia and Herzegovina"), ("BW", "Botswana"), ("BR", "Brazil"), ("BN", "Brunei"), ("BG", "Bulgaria"),
    ("BF", "Burkina Faso"), ("BI", "Burundi"), ("CV", "Cabo Verde"), ("KH", "Cambodia"), ("CM", "Cameroon"),
    ("CA", "Canada"), ("CF", "Central African Republic"), ("TD", "Chad"), ("CL", "Chile"), ("CN", "China"),
    ("CO", "Colombia"), ("KM", "Comoros"), ("CG", "Congo"), ("CD", "Democratic Republic of the Congo"),
    ("CR", "Costa Rica"), ("CI", "Côte d'Ivoire"), ("HR", "Croatia"), ("CU", "Cuba"), ("CY", "Cyprus"),
    ("CZ", "Czechia"), ("DK", "Denmark"), ("DJ", "Djibouti"), ("DM", "Dominica"), ("DO", "Dominican Republic"),
    ("EC", "Ecuador"), ("EG", "Egypt"), ("SV", "El Salvador"), ("GQ", "Equatorial Guinea"), ("ER", "Eritrea"),
    ("EE", "Estonia"), ("SZ", "Eswatini"), ("ET", "Ethiopia"), ("FJ", "Fiji"), ("FI", "Finland"), ("FR", "France"),
    ("GA", "Gabon"), ("GM", "Gambia"), ("GE", "Georgia"), ("DE", "Germany"), ("GH", "Ghana"), ("GR", "Greece"),
    ("GD", "Grenada"), ("GT", "Guatemala"), ("GN", "Guinea"), ("GW", "Guinea-Bissau"), ("GY", "Guyana"),
    ("HT", "Haiti"), ("HN", "Honduras"), ("HK", "Hong Kong"), ("HU", "Hungary"), ("IS", "Iceland"),
    ("IN", "India"), ("ID", "Indonesia"), ("IR", "Iran"), ("IQ", "Iraq"), ("IE", "Ireland"), ("IL", "Israel"),
    ("IT", "Italy"), ("JM", "Jamaica"), ("JP", "Japan"), ("JO", "Jordan"), ("KZ", "Kazakhstan"), ("KE", "Kenya"),
    ("KI", "Kiribati"), ("KW", "Kuwait"), ("KG", "Kyrgyzstan"), ("LA", "Laos"), ("LV", "Latvia"),
    ("LB", "Lebanon"), ("LS", "Lesotho"), ("LR", "Liberia"), ("LY", "Libya"), ("LI", "Liechtenstein"),
    ("LT", "Lithuania"), ("LU", "Luxembourg"), ("MO", "Macao"), ("MG", "Madagascar"), ("MW", "Malawi"),
    ("MY", "Malaysia"), ("MV", "Maldives"), ("ML", "Mali"), ("MT", "Malta"), ("MH", "Marshall Islands"),
    ("MR", "Mauritania"), ("MU", "Mauritius"), ("MX", "Mexico"), ("FM", "Micronesia"), ("MD", "Moldova"),
    ("MC", "Monaco"), ("MN", "Mongolia"), ("ME", "Montenegro"), ("MA", "Morocco"), ("MZ", "Mozambique"),
    ("MM", "Myanmar"), ("NA", "Namibia"), ("NR", "Nauru"), ("NP", "Nepal"), ("NL", "Netherlands"),
    ("NZ", "New Zealand"), ("NI", "Nicaragua"), ("NE", "Niger"), ("NG", "Nigeria"), ("KP", "North Korea"),
    ("MK", "North Macedonia"), ("NO", "Norway"), ("OM", "Oman"), ("PK", "Pakistan"), ("PW", "Palau"),
    ("PS", "Palestine"), ("PA", "Panama"), ("PG", "Papua New Guinea"), ("PY", "Paraguay"), ("PE", "Peru"),
    ("PH", "Philippines"), ("PL", "Poland"), ("PT", "Portugal"), ("PR", "Puerto Rico"), ("QA", "Qatar"),
    ("RO", "Romania"), ("RU", "Russia"), ("RW", "Rwanda"), ("KN", "Saint Kitts and Nevis"), ("LC", "Saint Lucia"),
    ("VC", "Saint Vincent and the Grenadines"), ("WS", "Samoa"), ("SM", "San Marino"),
    ("ST", "Sao Tome and Principe"), ("SA", "Saudi Arabia"), ("SN", "Senegal"), ("RS", "Serbia"),
    ("SC", "Seychelles"), ("SL", "Sierra Leone"), ("SG", "Singapore"), ("SK", "Slovakia"), ("SI", "Slovenia"),
    ("SB", "Solomon Islands"), ("SO", "Somalia"), ("ZA", "South Africa"), ("KR", "South Korea"),
    ("SS", "South Sudan"), ("ES", "Spain"), ("LK", "Sri Lanka"), ("SD", "Sudan"), ("SR", "Suriname"),
    ("SE", "Sweden"), ("CH", "Switzerland"), ("SY", "Syria"), ("TW", "Taiwan"), ("TJ", "Tajikistan"),
    ("TZ", "Tanzania"), ("TH", "Thailand"), ("TL", "Timor-Leste"), ("TG", "Togo"), ("TO", "Tonga"),
    ("TT", "Trinidad and Tobago"), ("TN", "Tunisia"), ("TR", "Türkiye"), ("TM", "Turkmenistan"), ("TV", "Tuvalu"),
    ("UG", "Uganda"), ("UA", "Ukraine"), ("AE", "United Arab Emirates"), ("GB", "United Kingdom"),
    ("US", "United States"), ("UY", "Uruguay"), ("UZ", "Uzbekistan"), ("VU", "Vanuatu"), ("VA", "Vatican City"),
    ("VE", "Venezuela"), ("VN", "Vietnam"), ("YE", "Yemen"), ("ZM", "Zambia"), ("ZW", "Zimbabwe"),
)

COUNTRY_ALIASES: dict[str, str] = {
    "usa": "US", "u.s.": "US", "u.s.a.": "US", "us": "US", "america": "US", "united states of america": "US",
    "uk": "GB", "u.k.": "GB", "great britain": "GB", "britain": "GB", "england": "GB", "scotland": "GB",
    "wales": "GB", "northern ireland": "GB", "uae": "AE", "u.a.e.": "AE", "emirates": "AE", "ksa": "SA",
    "turkey": "TR", "czech republic": "CZ", "holland": "NL", "the netherlands": "NL", "korea": "KR",
    "republic of korea": "KR", "russian federation": "RU", "viet nam": "VN", "ivory coast": "CI",
    "cape verde": "CV", "swaziland": "SZ", "burma": "MM", "macau": "MO", "deutschland": "DE",
}

# Cities abroad that Indian job seekers search most, by country.
FOREIGN_CITIES: dict[str, tuple[str, ...]] = {
    "US": ("New York", "San Francisco", "San Jose", "Seattle", "Austin", "Boston", "Chicago", "Los Angeles",
           "Dallas", "Houston", "Atlanta", "Washington", "Denver", "Raleigh", "Charlotte", "Phoenix",
           "San Diego", "Philadelphia", "Miami", "Minneapolis", "Detroit", "Pittsburgh", "Columbus",
           "Jersey City", "Newark", "Irvine", "Santa Clara", "Sunnyvale", "Mountain View", "Palo Alto",
           "Redmond", "Bellevue", "Plano", "Salt Lake City", "Nashville", "Portland", "Indianapolis",
           "St. Louis", "Kansas City", "Tampa", "Orlando", "Cincinnati", "Cleveland", "Baltimore", "Hartford"),
    "GB": ("London", "Manchester", "Birmingham", "Edinburgh", "Glasgow", "Leeds", "Bristol", "Cambridge",
           "Oxford", "Reading", "Liverpool", "Sheffield", "Nottingham", "Newcastle upon Tyne", "Cardiff",
           "Belfast", "Milton Keynes", "Leicester", "Southampton", "Coventry"),
    "CA": ("Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa", "Edmonton", "Mississauga", "Waterloo",
           "Winnipeg", "Halifax", "Brampton", "Hamilton", "Victoria", "Quebec City", "Saskatoon", "Regina"),
    "AU": ("Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide", "Canberra", "Gold Coast", "Hobart", "Darwin"),
    "NZ": ("Auckland", "Wellington", "Christchurch", "Hamilton", "Dunedin"),
    "DE": ("Berlin", "Munich", "Frankfurt", "Hamburg", "Cologne", "Stuttgart", "Düsseldorf", "Leipzig",
           "Dresden", "Nuremberg", "Hanover", "Bonn", "Karlsruhe", "Mannheim", "Darmstadt"),
    "NL": ("Amsterdam", "Rotterdam", "The Hague", "Utrecht", "Eindhoven", "Delft", "Leiden", "Groningen"),
    "IE": ("Dublin", "Cork", "Galway", "Limerick"),
    "FR": ("Paris", "Lyon", "Toulouse", "Marseille", "Nice", "Bordeaux", "Lille", "Nantes", "Grenoble"),
    "ES": ("Madrid", "Barcelona", "Valencia", "Seville", "Málaga", "Bilbao"),
    "IT": ("Milan", "Rome", "Turin", "Florence", "Bologna", "Naples"),
    "PT": ("Lisbon", "Porto"),
    "BE": ("Brussels", "Antwerp", "Ghent", "Leuven"),
    "CH": ("Zurich", "Geneva", "Basel", "Lausanne", "Bern", "Zug"),
    "AT": ("Vienna", "Graz", "Linz", "Salzburg"),
    "SE": ("Stockholm", "Gothenburg", "Malmö", "Uppsala"),
    "NO": ("Oslo", "Bergen", "Stavanger", "Trondheim"),
    "DK": ("Copenhagen", "Aarhus", "Odense"),
    "FI": ("Helsinki", "Espoo", "Tampere", "Oulu"),
    "PL": ("Warsaw", "Kraków", "Wrocław", "Gdańsk", "Poznań", "Łódź"),
    "CZ": ("Prague", "Brno"),
    "HU": ("Budapest",),
    "RO": ("Bucharest", "Cluj-Napoca", "Iași", "Timișoara"),
    "EE": ("Tallinn", "Tartu"),
    "LT": ("Vilnius", "Kaunas"),
    "LU": ("Luxembourg",),
    "AE": ("Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Al Ain"),
    "SA": ("Riyadh", "Jeddah", "Dammam", "Khobar", "Mecca", "Medina", "NEOM", "Jubail"),
    "QA": ("Doha", "Al Wakrah", "Lusail"),
    "KW": ("Kuwait City", "Ahmadi"),
    "OM": ("Muscat", "Salalah", "Sohar"),
    "BH": ("Manama",),
    "IL": ("Tel Aviv", "Jerusalem", "Haifa"),
    "TR": ("Istanbul", "Ankara", "Izmir"),
    "EG": ("Cairo", "Alexandria"),
    "SG": ("Singapore",),
    "MY": ("Kuala Lumpur", "Penang", "Johor Bahru", "Cyberjaya", "Petaling Jaya"),
    "TH": ("Bangkok", "Chiang Mai"),
    "ID": ("Jakarta", "Surabaya", "Bandung", "Bali"),
    "PH": ("Manila", "Makati", "Taguig", "Cebu City", "Quezon City"),
    "VN": ("Ho Chi Minh City", "Hanoi", "Da Nang"),
    "JP": ("Tokyo", "Osaka", "Yokohama", "Kyoto", "Nagoya", "Fukuoka"),
    "KR": ("Seoul", "Busan", "Incheon", "Pangyo"),
    "CN": ("Shanghai", "Beijing", "Shenzhen", "Guangzhou", "Hangzhou", "Chengdu"),
    "HK": ("Hong Kong",),
    "TW": ("Taipei", "Hsinchu"),
    "LK": ("Colombo", "Kandy"),
    "BD": ("Dhaka", "Chittagong"),
    "NP": ("Kathmandu", "Pokhara"),
    "PK": ("Karachi", "Lahore", "Islamabad"),
    "MV": ("Malé",),
    "MU": ("Port Louis", "Ebene"),
    "ZA": ("Johannesburg", "Cape Town", "Durban", "Pretoria"),
    "KE": ("Nairobi", "Mombasa"),
    "NG": ("Lagos", "Abuja"),
    "GH": ("Accra",),
    "TZ": ("Dar es Salaam",),
    "UG": ("Kampala",),
    "RW": ("Kigali",),
    "ET": ("Addis Ababa",),
    "MA": ("Casablanca", "Rabat"),
    "BR": ("São Paulo", "Rio de Janeiro", "Belo Horizonte", "Curitiba", "Porto Alegre"),
    "MX": ("Mexico City", "Guadalajara", "Monterrey"),
    "AR": ("Buenos Aires", "Córdoba"),
    "CL": ("Santiago",),
    "CO": ("Bogotá", "Medellín"),
    "PE": ("Lima",),
}

# US states, for matching postings such as "Austin, TX" to the United States.
US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}
CA_PROVINCES = ("Ontario", "British Columbia", "Quebec", "Alberta", "Manitoba", "Saskatchewan", "Nova Scotia",
                "New Brunswick", "Newfoundland and Labrador", "Prince Edward Island")
AU_STATES = ("New South Wales", "Victoria", "Queensland", "Western Australia", "South Australia", "Tasmania",
             "Australian Capital Territory", "Northern Territory")

ANYWHERE_IN_INDIA = "India"
REMOTE = "Remote"

COUNTRY_NAME = {code: name for code, name in COUNTRIES}
COUNTRY_CODE = {name.casefold(): code for code, name in COUNTRIES}


@dataclass(frozen=True)
class Place:
    kind: str  # "city", "state", "country", "remote"
    value: str  # stored value, e.g. "Kolkata" or "London (United Kingdom)"
    label: str  # shown to the user, e.g. "Kolkata, West Bengal"
    city: str = ""
    region: str = ""  # Indian state or union territory
    country: str = ""  # ISO alpha-2 code
    known: bool = True

    @property
    def in_india(self) -> bool:
        return self.country == "IN"

    @property
    def country_name(self) -> str:
        return COUNTRY_NAME.get(self.country, "")

    @property
    def search_text(self) -> str:
        """What job sites are asked for: "Kolkata, West Bengal, India", "London, United Kingdom"."""
        if self.kind == "remote":
            return REMOTE
        if self.kind == "country":
            return self.country_name or self.value
        if self.kind == "state":
            return f"{self.region}, India"
        if self.in_india:
            return f"{self.city}, {self.region}, India" if self.region and self.region != self.city else f"{self.city}, India"
        return f"{self.city}, {self.country_name}" if self.country_name else self.city

    @property
    def short(self) -> str:
        """A one-place name for job sites that take a city ("Kolkata") or country."""
        if self.kind == "city":
            return self.city
        if self.kind == "state":
            return self.region
        if self.kind == "country":
            return self.country_name or self.value
        return REMOTE


def _key(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\u00a0", " ")).strip().casefold()


@lru_cache(maxsize=1)
def _indian_cities() -> dict[str, list[str]]:
    """City name (case-folded) -> states it is in."""
    found: dict[str, list[str]] = {}
    for state, cities in INDIA.items():
        for city in cities:
            found.setdefault(city.casefold(), []).append(state)
    return found


# Where a city name exists in two states, the larger city keeps the plain name.
PRIMARY_STATE = {"aurangabad": "Maharashtra", "bilaspur": "Chhattisgarh", "hamirpur": "Himachal Pradesh",
                 "udaipur": "Rajasthan"}


def _city_value(city: str, state: str) -> str:
    states = _indian_cities().get(city.casefold(), [])
    if len(states) <= 1 or PRIMARY_STATE.get(city.casefold(), states[0]) == state:
        return city
    return f"{city} ({state})"


@lru_cache(maxsize=1)
def catalog() -> tuple[Place, ...]:
    """Every place offered in the picker, in display order."""
    places: list[Place] = [
        Place("country", ANYWHERE_IN_INDIA, "Anywhere in India", country="IN"),
        Place("remote", REMOTE, "Remote", country=""),
    ]
    for state, cities in INDIA.items():
        for city in cities:
            label = city if city == state else f"{city}, {state}"
            places.append(Place("city", _city_value(city, state), label, city=city, region=state, country="IN"))
        if not (state in UNION_TERRITORIES and len(cities) == 1):
            places.append(Place("state", state, f"Anywhere in {state}", region=state, country="IN"))
    for code, name in sorted(COUNTRIES, key=lambda item: item[1]):
        if code == "IN":
            continue
        places.append(Place("country", name, f"Anywhere in {name}", country=code))
        for city in FOREIGN_CITIES.get(code, ()):
            value = city if city == name else f"{city} ({name})"
            label = city if city == name else f"{city}, {name}"
            places.append(Place("city", value, label, city=city, country=code))
    # Chandigarh is listed under Haryana and as its own territory; keep one.
    unique: dict[str, Place] = {}
    for place in places:
        unique.setdefault(place.value.casefold(), place)
    return tuple(unique.values())


@lru_cache(maxsize=1)
def _by_value() -> dict[str, Place]:
    return {place.value.casefold(): place for place in catalog()}


@lru_cache(maxsize=4096)
def resolve(value: str) -> Place:
    """The place a stored or typed location names. Unknown text is kept as typed."""
    text = re.sub(r"\s+", " ", str(value or "")).strip(" ,;")
    key = _key(text)
    if not key:
        return Place("remote", REMOTE, REMOTE, known=False)
    places = _by_value()
    if key in places:
        return places[key]
    if key in {"remote", "work from home", "wfh", "anywhere", "worldwide", "remote (india)", "remote india"}:
        return places["remote"]
    if key in {"india", "anywhere in india", "pan india", "all india", "across india", "any location in india"}:
        return places["india"]
    match = re.fullmatch(r"anywhere in (.+)", key)
    if match:
        inner = resolve(match.group(1))
        if inner.kind in {"state", "country"}:
            return inner
    # "Kolkata, West Bengal", "London, UK", "Austin, TX, USA", "Pune (Maharashtra)"
    parts = [part.strip() for part in re.split(r"\s*[,(]\s*|\)\s*", text) if part.strip()]
    if parts:
        head = parts[0]
        rest = [_key(part) for part in parts[1:]]
        city = CITY_ALIASES.get(_key(head), head)
        states = _indian_cities().get(_key(city), [])
        if states:
            wanted_state = next((_state_name(part) for part in rest if _state_name(part)), "")
            state = wanted_state if wanted_state in states else PRIMARY_STATE.get(_key(city), states[0])
            return places.get(_city_value(city, state).casefold()) or Place(
                "city", _city_value(city, state), f"{city}, {state}", city=city, region=state, country="IN")
        state = _state_name(head)
        if state and not rest:
            return places[state.casefold()]
        code = _country_code(head)
        if code and not rest:
            name = COUNTRY_NAME[code]
            return places.get(name.casefold()) or Place("country", name, f"Anywhere in {name}", country=code)
        country_code = next((_country_code(part) for part in reversed(rest) if _country_code(part)), "")
        if not country_code and any(part.upper() in US_STATES or part.title() in US_STATES.values() for part in parts[1:]):
            country_code = "US"
        for code, cities in FOREIGN_CITIES.items():
            if country_code and code != country_code:
                continue
            for item in cities:
                if _key(item) == _key(head):
                    name = COUNTRY_NAME[code]
                    value = item if item == name else f"{item} ({name})"
                    return places.get(value.casefold()) or Place("city", value, f"{item}, {name}", city=item, country=code)
        if country_code:
            name = COUNTRY_NAME[country_code]
            return Place("city", f"{head} ({name})", f"{head}, {name}", city=head, country=country_code, known=False)
    # Free text we do not know: searched as typed, assumed to be in India.
    return Place("city", text, text, city=text, country="IN", known=False)


def _state_name(value: str) -> str:
    key = _key(value)
    if key in STATE_ALIASES:
        return STATE_ALIASES[key]
    for state in INDIA:
        if key == state.casefold():
            return state
    return ""


def _country_code(value: str) -> str:
    key = _key(value).strip(".")
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    if key in COUNTRY_CODE:
        return COUNTRY_CODE[key]
    if len(key) == 2 and key.upper() in COUNTRY_NAME and key not in {"in", "us", "uk"}:
        return key.upper()
    return ""


def split_values(value: str | tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Stored locations ("Kolkata, Pune, London (United Kingdom)") as a tuple."""
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[,;\n]+", str(value or ""))
    return tuple(dict.fromkeys(item.strip() for item in items if item and item.strip()))


def payload() -> dict:
    """The picker's list for the browser."""
    return {
        "places": [{"value": place.value, "label": place.label, "kind": place.kind} for place in catalog()],
        "popular": [
            "India", "Remote", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "New Delhi", "Gurugram", "Noida",
            "Chennai", "Kolkata", "Ahmedabad", "Kochi", "Jaipur", "Chandigarh",
            "Dubai (United Arab Emirates)", "Singapore", "London (United Kingdom)", "United States", "Canada",
            "Germany", "Australia",
        ],
    }


# ----------------------------------------------------------- location matching
@lru_cache(maxsize=1)
def _all_city_names() -> dict[str, tuple[str, str]]:
    """Every known city and alias (case-folded) -> (canonical city, country code)."""
    names: dict[str, tuple[str, str]] = {}
    for state, cities in INDIA.items():
        for city in cities:
            names.setdefault(city.casefold(), (city, "IN"))
    for alias, city in CITY_ALIASES.items():
        names.setdefault(alias, (city, "IN"))
    for code, cities in FOREIGN_CITIES.items():
        for city in cities:
            names.setdefault(city.casefold(), (city, code))
    return names


_CITY_SCAN_CACHE: dict[str, re.Pattern[str]] = {}


def _city_pattern() -> re.Pattern[str]:
    pattern = _CITY_SCAN_CACHE.get("all")
    if pattern is None:
        names = sorted(_all_city_names(), key=len, reverse=True)
        pattern = re.compile(r"(?<![\w])(" + "|".join(re.escape(name) for name in names) + r")(?![\w])", re.I)
        _CITY_SCAN_CACHE["all"] = pattern
    return pattern


def cities_in(text: str) -> list[tuple[str, str]]:
    """Known cities named in a posting's location text, as (city, country code)."""
    found: list[tuple[str, str]] = []
    for match in _city_pattern().finditer(text or ""):
        item = _all_city_names()[match.group(1).casefold()]
        if item not in found:
            found.append(item)
    return found


def countries_in(text: str) -> set[str]:
    """Country codes a posting's location names: countries, US states, Indian states."""
    lowered = f" {_key(text)} "
    codes: set[str] = set()
    for code, name in COUNTRIES:
        if re.search(rf"(?<![\w]){re.escape(name.casefold())}(?![\w])", lowered):
            codes.add(code)
    for alias, code in COUNTRY_ALIASES.items():
        if re.search(rf"(?<![\w.]){re.escape(alias)}(?![\w])", lowered):
            codes.add(code)
    if re.search(r",\s*(?:" + "|".join(US_STATES) + r")\b", text or ""):
        codes.add("US")
    if any(re.search(rf"(?<![\w]){re.escape(state.casefold())}(?![\w])", lowered) for state in US_STATES.values()
           if state.casefold() not in {"georgia", "washington", "indiana"}):
        codes.add("US")
    if any(province.casefold() in lowered for province in CA_PROVINCES):
        codes.add("CA")
    if any(state.casefold() in lowered for state in AU_STATES if state != "Victoria"):
        codes.add("AU")
    if any(state.casefold() in lowered for state in INDIA if state not in {"Delhi", "Chandigarh"}):
        codes.add("IN")
    for _, code in cities_in(text):
        codes.add(code)
    return codes


def states_in(text: str) -> set[str]:
    lowered = _key(text)
    found = {state for state in INDIA if re.search(rf"(?<![\w]){re.escape(state.casefold())}(?![\w])", lowered)}
    for city, code in cities_in(text):
        if code == "IN":
            found.update(_indian_cities().get(city.casefold(), []))
    return found


# Cities around Delhi that share one job market.
NCR = frozenset({"Delhi", "New Delhi", "Gurugram", "Noida", "Greater Noida", "Ghaziabad", "Faridabad", "Dwarka",
                 "Okhla", "Saket", "Manesar"})
_METRO_AREAS = (
    NCR,
    frozenset({"Mumbai", "Navi Mumbai", "Thane", "Kalyan", "Dombivli", "Vasai-Virar", "Bhiwandi", "Panvel"}),
    frozenset({"Kolkata", "Howrah", "Salt Lake City", "New Town", "Rajarhat", "Dum Dum", "Barrackpore", "Barasat"}),
    frozenset({"Hyderabad", "Secunderabad", "Gachibowli", "HITEC City", "Kondapur", "Madhapur"}),
    frozenset({"Pune", "Pimpri-Chinchwad", "Hinjewadi", "Chakan", "Talegaon"}),
    frozenset({"Bengaluru"}),
    frozenset({"Chennai", "Ambattur", "Sriperumbudur", "Oragadam", "Chengalpattu"}),
    frozenset({"Kochi", "Kakkanad"}),
    frozenset({"Thiruvananthapuram", "Technopark"}),
    frozenset({"Chandigarh", "Mohali", "Panchkula", "Zirakpur"}),
)


_METRO_HEADS = ("Delhi", "Mumbai", "Kolkata", "Hyderabad", "Pune", "Bengaluru", "Chennai", "Kochi",
                "Thiruvananthapuram", "Chandigarh")


def same_metro(a: str, b: str) -> bool:
    return a == b or any(a in area and b in area for area in _METRO_AREAS)


def metro_head(city: str) -> str:
    """The main city of the metro area a locality belongs to ("Salt Lake City" -> "Kolkata")."""
    for head, area in zip(_METRO_HEADS, _METRO_AREAS):
        if city in area:
            return head
    return city


def is_foreign_only(text: str, allowed_countries: set[str]) -> bool:
    """A posting restricted to countries the user did not choose."""
    named = countries_in(text)
    region = re.search(r"\b(?:europe|emea|eu only|latam|latin america|americas|north america|apac only)\b", text or "", re.I)
    if named:
        return not (named & allowed_countries)
    return bool(region)


def place_fit(place: Place, job_location: str, job_remote: bool) -> float:
    """How well one chosen place covers a posting's location (0 to 1)."""
    text = job_location or ""
    if place.kind == "remote":
        return 0.0  # handled by the caller, which knows every chosen country
    job_cities = cities_in(text)
    if place.kind == "city":
        if any(same_metro(place.city, city) for city, _ in job_cities):
            return 1.0
        if re.search(rf"(?<![\w]){re.escape(place.city.casefold())}(?![\w])", _key(text)):
            return 1.0
        return 0.0
    if place.kind == "state":
        if place.region in states_in(text):
            return 1.0
        return 0.0
    # Anywhere in a country.
    named = countries_in(text)
    if place.country in named:
        return 0.95
    if place.country == "IN" and not named and not job_remote and re.search(r"\b(?:pan india|multiple locations|various)\b", text, re.I):
        return 0.9
    return 0.0
