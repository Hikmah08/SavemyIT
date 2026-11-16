from fastapi import APIRouter

router = APIRouter()

LOCATION_DATA = {
    "United Kingdom": {
        "Greater London": ["London", "Westminster", "Camden", "Greenwich"],
        "West Midlands": ["Birmingham", "Coventry", "Wolverhampton"],
        "Greater Manchester": ["Manchester", "Salford", "Bolton"],
        "Scotland": ["Edinburgh", "Glasgow", "Aberdeen"],
        "South West": ["Bristol", "Bath", "Exeter"]
    },
    "Nigeria": {
        "Lagos State": ["Lagos", "Ikeja", "Lekki", "Yaba", "Victoria Island"],
        "Federal Capital Territory": ["Abuja", "Garki", "Wuse", "Maitama"],
        "Ogun State": ["Abeokuta", "Ijebu Ode", "Sagamu", "Ota"],
        "Oyo State": ["Ibadan", "Ogbomoso", "Oyo"],
        "Rivers State": ["Port Harcourt", "Obio-Akpor", "Bonny"],
        "Enugu State": ["Enugu", "Nsukka"],
        "Kaduna State": ["Kaduna", "Zaria"],
        "Kano State": ["Kano"],
        "Delta State": ["Warri", "Asaba"],
        "Anambra State": ["Awka", "Onitsha", "Nnewi"],
        "Edo State": ["Benin City"],
        "Kwara State": ["Ilorin"],
        "Osun State": ["Osogbo", "Ile-Ife"],
        "Ondo State": ["Akure", "Ondo"],
        "Akwa Ibom State": ["Uyo"],
        "Cross River State": ["Calabar"],
        "Plateau State": ["Jos"],
        "Abia State": ["Umuahia", "Aba"],
        "Adamawa State": ["Yola"],
        "Bauchi State": ["Bauchi"],
        "Bayelsa State": ["Yenagoa"],
        "Benue State": ["Makurdi"],
        "Borno State": ["Maiduguri"],
        "Ebonyi State": ["Abakaliki"],
        "Ekiti State": ["Ado-Ekiti"],
        "Gombe State": ["Gombe"],
        "Imo State": ["Owerri"],
        "Jigawa State": ["Dutse"],
        "Katsina State": ["Katsina"],
        "Kebbi State": ["Birnin Kebbi"],
        "Kogi State": ["Lokoja"],
        "Nasarawa State": ["Lafia"],
        "Niger State": ["Minna"],
        "Sokoto State": ["Sokoto"],
        "Taraba State": ["Jalingo"],
        "Yobe State": ["Damaturu"],
        "Zamfara State": ["Gusau"]
    },
    "United States": {
        "California": ["San Francisco", "San Jose", "Los Angeles", "San Diego"],
        "New York": ["New York City", "Buffalo", "Rochester"],
        "Washington": ["Seattle", "Bellevue", "Redmond"],
        "Texas": ["Austin", "Dallas", "Houston"],
        "Massachusetts": ["Boston", "Cambridge"]
    },
    "Germany": {
        "Berlin": ["Berlin"],
        "Bavaria": ["Munich", "Nuremberg"],
        "Hesse": ["Frankfurt", "Wiesbaden"]
    },
    "Canada": {
        "Ontario": ["Toronto", "Ottawa", "Waterloo"],
        "British Columbia": ["Vancouver", "Victoria"],
        "Quebec": ["Montreal", "Quebec City"]
    }
}

@router.get("/tree")
def get_location_tree():
    return LOCATION_DATA

@router.get("/countries")
def get_countries():
    return list(LOCATION_DATA.keys())

@router.get("/regions/{country}")
def get_regions(country: str):
    return list(LOCATION_DATA.get(country, {}).keys())

@router.get("/cities/{country}/{region}")
def get_cities(country: str, region: str):
    return LOCATION_DATA.get(country, {}).get(region, [])
