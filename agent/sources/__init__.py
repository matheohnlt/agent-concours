from .contestgirl import fetch as fetch_contestgirl
from .jeuconcoursbiz import fetch as fetch_jeuconcoursbiz
from .ledemondujeu import fetch as fetch_ledemondujeu

SOURCES = [fetch_ledemondujeu, fetch_jeuconcoursbiz, fetch_contestgirl]
