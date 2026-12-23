"""Reference geography: 40 Indian districts / cities used by the demo dataset.

Coordinates and populations are approximate and only meant for demonstration.
Replace them with your official district master list when using real data.
"""

# (id, name, state, lat, lon, population in thousands, approximate)
DISTRICTS = [
    ("d01", "Delhi", "Delhi", 28.61, 77.21, 16800),
    ("d02", "Mumbai", "Maharashtra", 19.08, 72.88, 12500),
    ("d03", "Pune", "Maharashtra", 18.52, 73.86, 9400),
    ("d04", "Nagpur", "Maharashtra", 21.15, 79.09, 4600),
    ("d05", "Kolkata", "West Bengal", 22.57, 88.36, 4500),
    ("d06", "Chennai", "Tamil Nadu", 13.08, 80.27, 7100),
    ("d07", "Coimbatore", "Tamil Nadu", 11.02, 76.96, 3500),
    ("d08", "Madurai", "Tamil Nadu", 9.93, 78.12, 3000),
    ("d09", "Bengaluru", "Karnataka", 12.97, 77.59, 13000),
    ("d10", "Mysuru", "Karnataka", 12.30, 76.64, 3000),
    ("d11", "Hyderabad", "Telangana", 17.39, 78.49, 4000),
    ("d12", "Warangal", "Telangana", 17.97, 79.59, 1800),
    ("d13", "Visakhapatnam", "Andhra Pradesh", 17.69, 83.22, 4300),
    ("d14", "Vijayawada", "Andhra Pradesh", 16.51, 80.65, 2200),
    ("d15", "Guntur", "Andhra Pradesh", 16.31, 80.44, 2100),
    ("d16", "Tirupati", "Andhra Pradesh", 13.63, 79.42, 2200),
    ("d17", "Kochi", "Kerala", 9.93, 76.27, 3300),
    ("d18", "Thiruvananthapuram", "Kerala", 8.52, 76.94, 3300),
    ("d19", "Kozhikode", "Kerala", 11.26, 75.78, 3100),
    ("d20", "Ahmedabad", "Gujarat", 23.02, 72.57, 7200),
    ("d21", "Surat", "Gujarat", 21.17, 72.83, 6100),
    ("d22", "Jaipur", "Rajasthan", 26.91, 75.79, 6600),
    ("d23", "Jodhpur", "Rajasthan", 26.24, 73.02, 3700),
    ("d24", "Lucknow", "Uttar Pradesh", 26.85, 80.95, 4600),
    ("d25", "Kanpur", "Uttar Pradesh", 26.45, 80.35, 4600),
    ("d26", "Varanasi", "Uttar Pradesh", 25.32, 82.97, 3700),
    ("d27", "Patna", "Bihar", 25.59, 85.14, 5800),
    ("d28", "Gaya", "Bihar", 24.80, 85.00, 4400),
    ("d29", "Bhopal", "Madhya Pradesh", 23.26, 77.41, 2400),
    ("d30", "Indore", "Madhya Pradesh", 22.72, 75.86, 3300),
    ("d31", "Raipur", "Chhattisgarh", 21.25, 81.63, 4100),
    ("d32", "Ranchi", "Jharkhand", 23.34, 85.31, 2900),
    ("d33", "Bhubaneswar", "Odisha", 20.30, 85.82, 2300),
    ("d34", "Guwahati", "Assam", 26.14, 91.74, 1250),
    ("d35", "Chandigarh", "Chandigarh", 30.73, 76.78, 1100),
    ("d36", "Ludhiana", "Punjab", 30.90, 75.86, 3500),
    ("d37", "Amritsar", "Punjab", 31.63, 74.87, 2500),
    ("d38", "Dehradun", "Uttarakhand", 30.32, 78.03, 1700),
    ("d39", "Srinagar", "Jammu and Kashmir", 34.08, 74.80, 1300),
    ("d40", "Panaji", "Goa", 15.50, 73.83, 820),
]

ZONE_BY_STATE = {
    "Andhra Pradesh": "south", "Telangana": "south", "Tamil Nadu": "south",
    "Karnataka": "south", "Kerala": "south",
    "West Bengal": "east", "Bihar": "east", "Odisha": "east", "Jharkhand": "east",
    "Delhi": "north", "Uttar Pradesh": "north", "Punjab": "north", "Chandigarh": "north",
    "Uttarakhand": "north", "Jammu and Kashmir": "north", "Rajasthan": "north",
    "Maharashtra": "west", "Gujarat": "west", "Goa": "west",
    "Madhya Pradesh": "central", "Chhattisgarh": "central",
    "Assam": "northeast",
}

# Common alternative names, used by the signal extractor and the assistant.
ALIASES = {
    "bangalore": "Bengaluru", "vizag": "Visakhapatnam", "bezawada": "Vijayawada",
    "bombay": "Mumbai", "calcutta": "Kolkata", "madras": "Chennai",
    "trivandrum": "Thiruvananthapuram", "cochin": "Kochi", "ernakulam": "Kochi",
    "gauhati": "Guwahati", "new delhi": "Delhi", "mysore": "Mysuru",
    "calicut": "Kozhikode", "benaras": "Varanasi", "banaras": "Varanasi",
    "bhubaneshwar": "Bhubaneswar", "ntr district": "Vijayawada",
    # Hindi / Telugu spellings of a few common names
    "दिल्ली": "Delhi", "मुंबई": "Mumbai", "पटना": "Patna", "लखनऊ": "Lucknow",
    "హైదరాబాద్": "Hyderabad", "విజయవాడ": "Vijayawada", "విశాఖపట్నం": "Visakhapatnam",
    "గుంటూరు": "Guntur", "తిరుపతి": "Tirupati",
}
