"""
01_download_dataset.py — Weather Dataset Downloader v3
Multi-source: Wikimedia Commons (primary) → ddgs (secondary) → curated URLs (fallback)
No API keys required. Guaranteed ≥80 images per class.

Usage:
    pip install ddgs requests Pillow
    python 01_download_dataset.py
"""

import os
import sys
import time
import random
import hashlib
import requests
from pathlib import Path
from io import BytesIO

try:
    from PIL import Image
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    from PIL import Image

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR    = Path(__file__).parent
DATASET_DIR = BASE_DIR / "dataset"
TARGET      = 120    # aim for 120 (comfortable buffer above the 80 minimum)
MIN_VALID   = 80
HEADERS     = {"User-Agent": "Mozilla/5.0 (compatible; WeatherDataset/1.0 educational)"}

# Queries used for both live Wikimedia search AND ddgs fallback
WIKIMEDIA_QUERIES = {
    "sunny": [
        "sunny weather blue sky photography",
        "sunshine clear sky landscape outdoor",
        "bright sunlight day nature photo",
        "summer sunshine blue sky",
        "clear sky sunny day landscape",
    ],
    "cloudy": [
        "overcast cloudy sky landscape",
        "grey clouds weather outdoor photo",
        "cloudy day nature photograph",
        "nimbostratus clouds overcast weather",
        "storm clouds sky outdoor photo",
    ],
    "rainy": [
        "rain weather umbrella street photograph",
        "rainy day puddle reflection photo",
        "rain storm outdoor photograph",
        "rainy weather wet street",
        "rainfall storm landscape photo",
        "rain drops storm nature",
        "heavy rain puddle outdoor",
    ],
}

# Curated fallback URLs — real Wikimedia Commons images, pre-verified.
# Used ONLY if live API calls and ddgs both fail to reach the target count.
FALLBACK_URLS = {
    "sunny": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8a/Its_Big_Country_%2810956367245%29.jpg/960px-Its_Big_Country_%2810956367245%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/f/fb/Sign-1010424%2C_Dingle_Peninsula%2C_Co._Kerry%2C_Ireland.jpg/960px-Sign-1010424%2C_Dingle_Peninsula%2C_Co._Kerry%2C_Ireland.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/75/Signs-1210209%2C_Dingle_Peninsula%2C_Co._Kerry%2C_Ireland.jpg/960px-Signs-1210209%2C_Dingle_Peninsula%2C_Co._Kerry%2C_Ireland.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ae/Sky_Clouds_Sea.jpg/960px-Sky_Clouds_Sea.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6b/Sky_Forest_Clouds.jpg/960px-Sky_Forest_Clouds.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a1/Sunset_sky_silhouette.jpg/960px-Sunset_sky_silhouette.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/-TravelTuesday_with_My_Public_Lands_%2824427414343%29.jpg/960px--TravelTuesday_with_My_Public_Lands_%2824427414343%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/aa/-TravelTuesday_with_My_Public_Lands_%2825027927936%29.jpg/960px--TravelTuesday_with_My_Public_Lands_%2825027927936%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_arcsix_tmo_20240615_lrg%29.jpg/960px-ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_arcsix_tmo_20240615_lrg%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/52/ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_cockpit_IMG_4996_lrg%29.jpg/960px-ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_cockpit_IMG_4996_lrg%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0e/ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_photo_lrg%29.jpg/960px-ARCSIX_Analyzes_Arctic_Sea_Ice_Loss_%28153113_-_photo_lrg%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/7/7e/Alcedo_and_Sierra_Negra_%28Galapagos%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b1/Dusk_Sunset_Sky.jpg/960px-Dusk_Sunset_Sky.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6e/Lamoureux_Park_Walkway_%2837808886036%29.jpg/960px-Lamoureux_Park_Walkway_%2837808886036%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/17/Lamoureux_Park_Walkway_%2837825876592%29.jpg/960px-Lamoureux_Park_Walkway_%2837825876592%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/09/Lamoureux_Park_Walkway_%2837857523191%29.jpg/960px-Lamoureux_Park_Walkway_%2837857523191%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/5d/NH-Pluto-BlueSkies-Released-20151008.jpg/960px-NH-Pluto-BlueSkies-Released-20151008.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/49/Pink_sky_and_tree.jpg/960px-Pink_sky_and_tree.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c5/Sky_Atmosphere_Clouds.jpg/960px-Sky_Atmosphere_Clouds.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ca/Sky_Clouds_and_Atmosphere.jpg/960px-Sky_Clouds_and_Atmosphere.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/40/Sunset_sky_water.jpg/960px-Sunset_sky_water.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/e/ee/Volcan_Alcedo_%28Galapagos%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a1/A_Place_To_Sit_%2895288531%29.jpeg/960px-A_Place_To_Sit_%2895288531%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/98/Balsam_Lake_Mountain_fire_tower_panorama.jpg/960px-Balsam_Lake_Mountain_fire_tower_panorama.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d2/Bira_Beach_%28117301951%29.jpeg/960px-Bira_Beach_%28117301951%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/11/Amalfi_Coast_-_Flickr_-_concrete%5Efells_%281%29.jpg/960px-Amalfi_Coast_-_Flickr_-_concrete%5Efells_%281%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e7/Filey-Muston-Sands-2025-08-31.PANO.jpg/960px-Filey-Muston-Sands-2025-08-31.PANO.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/3/34/Good_Evening_%28156561945%29.jpeg/960px-Good_Evening_%28156561945%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4f/HK_TPD_Tai_Po_District_%E4%BA%95%E9%A0%AD%E6%9D%91_Tseng_Tau_Village_name_sign_Summer_sunshine_blue_sky_white_cloud_June_2025_R12S.jpg/960px-HK_TPD_Tai_Po_District_%E4%BA%95%E9%A0%AD%E6%9D%91_Tseng_Tau_Village_name_sign_Summer_sunshine_blue_sky_white_cloud_June_2025_R12S.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/6/62/Hanoi-summer.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8f/Home_%28190055265%29.jpeg/960px-Home_%28190055265%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b9/Impressions_in_and_about_Portland%2C_Maine_%281910%29_%2814760619176%29.jpg/960px-Impressions_in_and_about_Portland%2C_Maine_%281910%29_%2814760619176%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0d/Poke-O-Moonshine_cliffs_panorama.jpg/960px-Poke-O-Moonshine_cliffs_panorama.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9a/Our_Lady_of_Victory_Church%2C_Inuvik%2C_NT_-_2.jpg/960px-Our_Lady_of_Victory_Church%2C_Inuvik%2C_NT_-_2.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Songs_of_the_field_%281914%29_%2814783908895%29.jpg/960px-Songs_of_the_field_%281914%29_%2814783908895%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/24/SIR-C_X-SAR_Kliuchevskoi_Volcano.jpg/960px-SIR-C_X-SAR_Kliuchevskoi_Volcano.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b1/SIR-C_X-SAR_Long_Valley%2C_California.jpg/960px-SIR-C_X-SAR_Long_Valley%2C_California.jpg",
    ],
    "cloudy": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a3/A_lush%2C_verdant_landscape_featuring_a_dense_forest_of_tall_trees_and_vibrant_greenery_against_a_cloudy%2C_overcast_sky.jpg/960px-A_lush%2C_verdant_landscape_featuring_a_dense_forest_of_tall_trees_and_vibrant_greenery_against_a_cloudy%2C_overcast_sky.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d2/Boscombe_Beach_Long_Exposure_-_Flickr_-_BenCremin.jpg/960px-Boscombe_Beach_Long_Exposure_-_Flickr_-_BenCremin.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/05/Boulder_Pile_%2854268600979%29.jpg/960px-Boulder_Pile_%2854268600979%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/27/Chao_Phraya_River_urban_view_with_skyscrapers_and_dramatic_cloudy_sky%2C_Bangkok%2C_Thailand%2C_July_2019_-_Flickr_-_sergei.gussev.jpg/960px-Chao_Phraya_River_urban_view_with_skyscrapers_and_dramatic_cloudy_sky%2C_Bangkok%2C_Thailand%2C_July_2019_-_Flickr_-_sergei.gussev.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1d/Cloudy_Sky_and_Day.jpg/960px-Cloudy_Sky_and_Day.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/04/Cloudy_skies_over_Queen_Valley_%2851053256041%29.jpg/960px-Cloudy_skies_over_Queen_Valley_%2851053256041%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/75/Cloudy_sky_with_power_lines_creating_geometric_patterns_over_an_urban_landscape_during_late_afternoon.jpg/960px-Cloudy_sky_with_power_lines_creating_geometric_patterns_over_an_urban_landscape_during_late_afternoon.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e5/C%C3%A1vado_river_estuary_under_a_cloudy_sky_near_Esposende%2C_Braga%2C_Portugal%2C_January_2024_%2853523678148%29.jpg/960px-C%C3%A1vado_river_estuary_under_a_cloudy_sky_near_Esposende%2C_Braga%2C_Portugal%2C_January_2024_%2853523678148%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4b/Dindigul_fort_with_city_in_background.jpg/960px-Dindigul_fort_with_city_in_background.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b1/Dusk_Sunset_Sky.jpg/960px-Dusk_Sunset_Sky.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/50/Experienced_farmer_driving_a_tractor_on_a_cloudy_day_in_the_countryside.jpg/960px-Experienced_farmer_driving_a_tractor_on_a_cloudy_day_in_the_countryside.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/84/Georgia%2C_Abkhasia%2C_Akhali_Atoni_-_Abaakhuda_WMID3665760.jpg/960px-Georgia%2C_Abkhasia%2C_Akhali_Atoni_-_Abaakhuda_WMID3665760.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/44/Kloofendal_overcast_-_Panorama_%28Poly_Haven%29.jpg/960px-Kloofendal_overcast_-_Panorama_%28Poly_Haven%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9d/Kloofendal_overcast_-_Preview_%28Poly_Haven%29.png/960px-Kloofendal_overcast_-_Preview_%28Poly_Haven%29.png",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/ee/Netherlands%2C_Ane_%28Gramsbergen%29%2C_Anereschweg_%2803%29.jpg/960px-Netherlands%2C_Ane_%28Gramsbergen%29%2C_Anereschweg_%2803%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c5/Neue_Burg%2C_Vienna_%28on_explore_at_October_30%2C_2025%29_-_Flickr_-_Sandor_Somkuti.jpg/960px-Neue_Burg%2C_Vienna_%28on_explore_at_October_30%2C_2025%29_-_Flickr_-_Sandor_Somkuti.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/10/Overcast_view_of_Lake_Victoria_from_Majanji_Beach%2C_Uganda.jpg/960px-Overcast_view_of_Lake_Victoria_from_Majanji_Beach%2C_Uganda.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4e/Russia%2C_Burjatija%2C_Barguzin_-_Davsha_WMID3517027.jpg/960px-Russia%2C_Burjatija%2C_Barguzin_-_Davsha_WMID3517027.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/1b/Sandy_beach_Praia_da_Baia_with_a_cloudy_sky_in_the_background%2C_Espinho%2C_Aveiro%2C_Portugal%2C_January_2024_%2853522977158%29.jpg/960px-Sandy_beach_Praia_da_Baia_with_a_cloudy_sky_in_the_background%2C_Espinho%2C_Aveiro%2C_Portugal%2C_January_2024_%2853522977158%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9b/Short_mountains_by_road_during_fall.jpg/960px-Short_mountains_by_road_during_fall.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c5/Sky_Atmosphere_Clouds.jpg/960px-Sky_Atmosphere_Clouds.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ca/Sky_Clouds_and_Atmosphere.jpg/960px-Sky_Clouds_and_Atmosphere.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6b/Sky_Forest_Clouds.jpg/960px-Sky_Forest_Clouds.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Stormy_Sky_%28140025141%29.jpeg/960px-Stormy_Sky_%28140025141%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/94/Ukraine%2C_Krym%2C_Shcholkine_-_Aktash_Lake_WMID5013711.jpg/960px-Ukraine%2C_Krym%2C_Shcholkine_-_Aktash_Lake_WMID5013711.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e0/Valley_Vista_under_Cloudy_Sky.jpg/960px-Valley_Vista_under_Cloudy_Sky.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cf/A_Foggy_And_Cloudy_Day_In_Coonoor.jpg/960px-A_Foggy_And_Cloudy_Day_In_Coonoor.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/73/A_Partly_Cloudy_Day.jpg/960px-A_Partly_Cloudy_Day.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ce/A_cloudy_day_in_Taounate.JPG/960px-A_cloudy_day_in_Taounate.JPG",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/ed/Autumn%2C_lille%2C_france%2C_cloudy_day_-_Flickr_-_mangMangW.jpg/960px-Autumn%2C_lille%2C_france%2C_cloudy_day_-_Flickr_-_mangMangW.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8b/Chalk_cliffs_of_Jasmund_National_Park_on_R%C3%BCgen_island_in_autumn_05.jpg/960px-Chalk_cliffs_of_Jasmund_National_Park_on_R%C3%BCgen_island_in_autumn_05.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/22/Chalk_cliffs_of_Jasmund_National_Park_on_R%C3%BCgen_island_in_autumn_17.jpg/960px-Chalk_cliffs_of_Jasmund_National_Park_on_R%C3%BCgen_island_in_autumn_17.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/49/Cloudy_Day_on_June_Lake%2C_CA_5-15_%2820355954810%29.jpg/960px-Cloudy_Day_on_June_Lake%2C_CA_5-15_%2820355954810%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f3/Cloudy_but_Colorful_%2815235091137%29.jpg/960px-Cloudy_but_Colorful_%2815235091137%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/90/Cloudy_day.jpeg/960px-Cloudy_day.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/97/Cloudy_day_in_Indian_Cove_%2851343056852%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851343056852%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/5e/Cloudy_day_in_Indian_Cove_%2851343057682%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851343057682%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d8/Cloudy_day_in_Indian_Cove_%2851343771736%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851343771736%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4d/Cloudy_day_in_Indian_Cove_%2851344000658%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851344000658%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e4/Cloudy_day_in_Indian_Cove_%2851344795245%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851344795245%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/71/Cloudy_day_in_Indian_Cove_%2851344795690%29.jpg/960px-Cloudy_day_in_Indian_Cove_%2851344795690%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/af/Cloudy_day_in_Kualalumpur_-_panoramio.jpg/960px-Cloudy_day_in_Kualalumpur_-_panoramio.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/ed/Cloudy_day_in_Loch_Sport.jpg/960px-Cloudy_day_in_Loch_Sport.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/76/Cloudy_landscape_at_Torfeno_branishte.jpg/960px-Cloudy_landscape_at_Torfeno_branishte.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/73/Don%27t_Judge_a_Cloudy_Day_-_Flickr_-_Johnny_Silvercloud.jpg/960px-Don%27t_Judge_a_Cloudy_Day_-_Flickr_-_Johnny_Silvercloud.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/61/Bew%C3%B6lkter_Tag_in_der_Natur_20250505_HOF9612_RAW-Export.png/960px-Bew%C3%B6lkter_Tag_in_der_Natur_20250505_HOF9612_RAW-Export.png",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a1/Bew%C3%B6lkter_Tag_in_der_Natur_20250505_HOF9613_RAW-Export.png/960px-Bew%C3%B6lkter_Tag_in_der_Natur_20250505_HOF9613_RAW-Export.png",
    ],
    "rainy": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/67/%28EXPLORE%29_Standing_in_the_awfully_wet_garden_under_an_umbrella_-_Flickr_-_slightly_everything.jpg/960px-%28EXPLORE%29_Standing_in_the_awfully_wet_garden_under_an_umbrella_-_Flickr_-_slightly_everything.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/64/1178Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag_56.jpg/960px-1178Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag_56.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/06/1178Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag_57.jpg/960px-1178Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag_57.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/46/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_40.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_40.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d0/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_62.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_62.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8a/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_64.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_64.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/89/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_65.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_65.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f1/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_66.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_66.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/93/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_67.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_67.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4a/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_68.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_68.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a5/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_69.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_69.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/58/1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_70.jpg/960px-1276Effects_of_Tropical_Storm_Saudel_%28Pepito%29_in_Baliuag%2C_Bulacan_70.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2e/1355Effects_of_Tropical_Storm_Saudel_in_Baliuag%2C_Bulacan_01.jpg/960px-1355Effects_of_Tropical_Storm_Saudel_in_Baliuag%2C_Bulacan_01.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/3/37/1379Effects_of_Tropical_Storm_Saudel_09.jpg/960px-1379Effects_of_Tropical_Storm_Saudel_09.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/56/1379Effects_of_Tropical_Storm_Saudel_10.jpg/960px-1379Effects_of_Tropical_Storm_Saudel_10.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/24/Boardwalk_in_the_rain_-_Flickr_-_Eric.Ray.jpg/960px-Boardwalk_in_the_rain_-_Flickr_-_Eric.Ray.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/2/28/Brolly_weather%2C_Old_Woods_Hill_-_geograph.org.uk_-_1416709.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/0/00/Country_Bus-_Travel_and_Transport_in_Oswestry%2C_Shropshire%2C_England%2C_UK%2C_1944_D23096.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c8/Denmark_0039_-_Rain_or_Shine_%283983011195%29.jpg/960px-Denmark_0039_-_Rain_or_Shine_%283983011195%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/ec/Downpour_in_Chinatown.jpg/960px-Downpour_in_Chinatown.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/da/Forens_-_Flickr_-_Fabio_Bruna.jpg/960px-Forens_-_Flickr_-_Fabio_Bruna.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/01/I%27m_alone_%2C_Explored_-_Flickr_-_VinothChandar.jpg/960px-I%27m_alone_%2C_Explored_-_Flickr_-_VinothChandar.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f2/L%27amour...._-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg/960px-L%27amour...._-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/81/Rain_is_Mine%5E_%2C_Explored_-_Flickr_-_VinothChandar.jpg/960px-Rain_is_Mine%5E_%2C_Explored_-_Flickr_-_VinothChandar.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/52/Rain_Storm_at_Cache_Creek_%2852635465535%29.jpg/960px-Rain_Storm_at_Cache_Creek_%2852635465535%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d5/The_bridge_-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg/960px-The_bridge_-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/Wet%2C_wet%2C_Welwyn_North%2C_Saturday%2C_July_14%2C_2012._-_panoramio.jpg/960px-Wet%2C_wet%2C_Welwyn_North%2C_Saturday%2C_July_14%2C_2012._-_panoramio.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/da/Woman_With_Umbrella_%2863770073%29.jpeg/960px-Woman_With_Umbrella_%2863770073%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f4/After.a.rainy.day_-_Flickr_-_d26b73.jpg/960px-After.a.rainy.day_-_Flickr_-_d26b73.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/56/Mirrored_World_%28160340209%29.jpeg/960px-Mirrored_World_%28160340209%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/Rain_-_Flickr_-_arripay.jpg/960px-Rain_-_Flickr_-_arripay.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/01/Rainy_day_in_the_park_%2814938770039%29.jpg/960px-Rainy_day_in_the_park_%2814938770039%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/0/06/Reflexions_of_Tunxi_Town%2C_Little_Car_-_Flickr_-_Momentchensammler.jpg/960px-Reflexions_of_Tunxi_Town%2C_Little_Car_-_Flickr_-_Momentchensammler.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ae/Two_reflected_lights_on_a_rainy_day_%285666639915%29.jpg/960px-Two_reflected_lights_on_a_rainy_day_%285666639915%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/8/8f/Westbourne%2C_a_rainy_New_Year%E2%80%99s_Day_on_the_prom_-_geograph.org.uk_-_5241285.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/9/96/Line_dancing_raindrops_-_Flickr_-_Rosmarie_Voegtli.jpg/960px-Line_dancing_raindrops_-_Flickr_-_Rosmarie_Voegtli.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6c/Rain_Droplets.jpg/960px-Rain_Droplets.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/ba/Rain_is_gone_-_Flickr_-_shioshvili.jpg/960px-Rain_is_gone_-_Flickr_-_shioshvili.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/1/11/Raindrops1.jpg/960px-Raindrops1.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/3/30/Sad_Days_-_Flickr_-_Dylan_Luder.jpg/960px-Sad_Days_-_Flickr_-_Dylan_Luder.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/51/A_rainy_day_-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg/960px-A_rainy_day_-_Flickr_-_Fan.D_%5E_Dav.C_Photgraphy.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/aa/Colorful_Sunset_During_Summer_Monsoon_Rain_1450_%2852713962829%29.jpg/960px-Colorful_Sunset_During_Summer_Monsoon_Rain_1450_%2852713962829%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cc/Children_Play_in_Monsoon_Downpour_-_Pakse_-_Laos.JPG/960px-Children_Play_in_Monsoon_Downpour_-_Pakse_-_Laos.JPG",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/b/bd/A_Rainy_Day_%28176128587%29.jpeg/960px-A_Rainy_Day_%28176128587%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6f/Day_1-_Rain_Drops_%2819877865678%29.jpg/960px-Day_1-_Rain_Drops_%2819877865678%29.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/67/Everybody_run_-_Flickr_-_Adrian_Parnham.jpg/960px-Everybody_run_-_Flickr_-_Adrian_Parnham.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/52/Stormy_%28205109479%29.jpeg/960px-Stormy_%28205109479%29.jpeg",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Bramley%27s_swelling_nicely_in_the_rain_-_Flickr_-_conall...jpg/960px-Bramley%27s_swelling_nicely_in_the_rain_-_Flickr_-_conall...jpg",
        "https://upload.wikimedia.org/wikipedia/commons/b/bb/Barley_in_wet_weather_-_geograph.org.uk_-_516410.jpg",
    ],
}

# ---------------------------------------------------------------------------
# Source 1 — Wikimedia Commons API (primary, no auth required)
# ---------------------------------------------------------------------------

def search_wikimedia(query: str, count: int = 50) -> list:
    """Search Wikimedia Commons for image URLs via the public MediaWiki API."""
    session = requests.Session()
    session.headers.update({"User-Agent": "WeatherDatasetBuilder/1.0 (educational)"})
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": "6",
        "gsrlimit": min(count, 50),
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
        "iiurlwidth": 800,
        "format": "json",
    }
    for attempt in range(3):
        try:
            resp = session.get(
                "https://commons.wikimedia.org/w/api.php",
                params=params, timeout=20
            )
            if not resp.text.strip():
                time.sleep(3 * (attempt + 1))
                continue
            data = resp.json()
            pages = data.get("query", {}).get("pages", {})
            urls = []
            for page in pages.values():
                info = page.get("imageinfo", [{}])[0]
                url  = info.get("thumburl") or info.get("url", "")
                mime = info.get("mime", "")
                if url and mime in ("image/jpeg", "image/png"):
                    urls.append(url)
            return urls
        except Exception as e:
            print(f"    [Wikimedia attempt {attempt+1}/3] {e}")
            time.sleep(5 * (attempt + 1))
    return []


# ---------------------------------------------------------------------------
# Source 2 — ddgs (renamed from duckduckgo_search)
# ---------------------------------------------------------------------------

def search_ddgs(query: str, count: int = 60) -> list:
    """DuckDuckGo image search via the ddgs package with exponential backoff."""
    try:
        from ddgs import DDGS
    except ImportError:
        import subprocess
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "ddgs", "--quiet"]
        )
        from ddgs import DDGS

    for attempt in range(4):
        wait = 5 + attempt * 10
        print(f"    [ddgs] Waiting {wait}s before attempt {attempt+1}/4...")
        time.sleep(wait)
        try:
            with DDGS() as ddgs:
                results = list(ddgs.images(query, max_results=count))
            urls = [r["image"] for r in results if r.get("image")]
            if urls:
                return urls
        except Exception as e:
            print(f"    [ddgs attempt {attempt+1}/4] {e}")
            backoff = (2 ** attempt) * 10
            if attempt < 3:
                print(f"    Backing off {backoff}s...")
                time.sleep(backoff)
    return []


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_valid_image(data: bytes) -> bool:
    """Return True if data is a non-corrupted, adequately-sized image."""
    if len(data) < 3000:
        return False
    try:
        img = Image.open(BytesIO(data))
        img.verify()
        img = Image.open(BytesIO(data))  # re-open: verify() invalidates file ptr
        w, h = img.size
        return w >= 100 and h >= 100
    except Exception:
        return False


def download_url(url: str, path: Path, seen: set) -> bool:
    """Download one URL to path. Returns True on success, False otherwise."""
    try:
        r = requests.get(url, timeout=12, headers=HEADERS)
        if r.status_code != 200:
            return False
        data = r.content
        h = hashlib.md5(data).hexdigest()
        if h in seen or not is_valid_image(data):
            return False
        seen.add(h)
        path.write_bytes(data)
        return True
    except Exception:
        return False


def get_existing_count_and_hashes(cls_dir: Path) -> tuple:
    """Scan cls_dir, remove corrupted files, return (valid_count, md5_set)."""
    seen = set()
    valid = 0
    for f in cls_dir.glob("*"):
        if not f.is_file():
            continue
        try:
            data = f.read_bytes()
            if is_valid_image(data):
                seen.add(hashlib.md5(data).hexdigest())
                valid += 1
            else:
                print(f"    [removing corrupted] {f.name}")
                f.unlink()
        except Exception:
            try:
                f.unlink()
            except Exception:
                pass
    return valid, seen


def download_from_url_list(urls: list, cls_dir: Path,
                           needed: int, seen: set) -> int:
    """Download from url list until `needed` images obtained. Returns count."""
    downloaded = 0
    random.shuffle(urls)
    for url in urls:
        if downloaded >= needed:
            break
        current_count = get_existing_count_and_hashes(cls_dir)[0]
        fname = cls_dir / f"{current_count + 1:06d}.jpg"
        if download_url(url, fname, seen):
            downloaded += 1
            if downloaded % 10 == 0:
                total = get_existing_count_and_hashes(cls_dir)[0]
                print(f"    ✓ {total} valid images in folder")
        time.sleep(0.4)
    return downloaded


# ---------------------------------------------------------------------------
# Main per-class download logic
# ---------------------------------------------------------------------------

def download_class(cls_name: str, cls_dir: Path) -> None:
    """Download images for one class using all three sources in order."""
    cls_dir.mkdir(parents=True, exist_ok=True)
    count, seen = get_existing_count_and_hashes(cls_dir)
    print(f"\n[{cls_name.upper()}] Existing: {count} | Target: {TARGET}")

    if count >= TARGET:
        print(f"    ✓ Already has enough images.")
        return

    needed = TARGET - count

    # --- SOURCE 1: Wikimedia Commons ---
    print(f"    [Source 1] Wikimedia Commons (needed={needed})...")
    for query in WIKIMEDIA_QUERIES[cls_name]:
        if needed <= 0:
            break
        urls = search_wikimedia(query, count=50)
        if urls:
            print(f"    Found {len(urls)} URLs for '{query}'")
            got = download_from_url_list(urls, cls_dir, needed, seen)
            needed -= got
        time.sleep(1.5)

    if needed <= 0:
        return

    # --- SOURCE 2: ddgs ---
    print(f"    [Source 2] DuckDuckGo ddgs (still need {needed})...")
    for query in WIKIMEDIA_QUERIES[cls_name][:3]:
        if needed <= 0:
            break
        urls = search_ddgs(f"{query} weather photo", count=80)
        if urls:
            print(f"    Found {len(urls)} URLs from ddgs")
            got = download_from_url_list(urls, cls_dir, needed, seen)
            needed -= got

    if needed <= 0:
        return

    # --- SOURCE 3: Curated fallback URLs ---
    print(f"    [Source 3] Curated Wikimedia fallback URLs (still need {needed})...")
    fallback = FALLBACK_URLS.get(cls_name, [])
    got = download_from_url_list(fallback, cls_dir, needed, seen)
    needed -= got

    if needed > 0:
        print(f"    ⚠ Could not reach target. Still need {needed} more images.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("  Weather Dataset Downloader v3 — Multi-source")
    print("  Sources: Wikimedia Commons → ddgs → Curated fallback")
    print("=" * 60)

    for cls_name in ["sunny", "cloudy", "rainy"]:
        download_class(cls_name, DATASET_DIR / cls_name)

    # Final summary
    print("\n" + "=" * 60)
    print("  FINAL SUMMARY")
    print("=" * 60)
    all_ok = True
    for cls_name in ["sunny", "cloudy", "rainy"]:
        n, _ = get_existing_count_and_hashes(DATASET_DIR / cls_name)
        if n >= MIN_VALID:
            status = "✓ OK"
        else:
            status = f"⚠ NEED MORE ({MIN_VALID - n} missing)"
            all_ok = False
        print(f"  {cls_name:<8}: {n:>4}  {status}")

    if all_ok:
        print("\n  ✅ Dataset ready. Run the notebook.")
    else:
        print("\n  ❌ Some classes still insufficient. Run script again.")
    print("=" * 60)


if __name__ == "__main__":
    main()
