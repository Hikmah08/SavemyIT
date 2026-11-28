/**
 * On-device nearest-city lookup for the "Use my current location" control.
 *
 * Coordinates never leave the browser: they are compared with a fixed list of the
 * city centres that the location filter supports. If no supported city is within
 * MAX_DISTANCE_KM, no location is guessed.
 */
export interface NearestCity {
  country: string;
  region: string;
  city: string;
  distanceKm: number;
}

const MAX_DISTANCE_KM = 60;

// [country, region, city, latitude, longitude] — public city-centre coordinates.
const CITY_CENTRES: ReadonlyArray<readonly [string, string, string, number, number]> = [
  ["Nigeria", "Lagos State", "Lagos", 6.5244, 3.3792],
  ["Nigeria", "Lagos State", "Ikeja", 6.6018, 3.3515],
  ["Nigeria", "Federal Capital Territory", "Abuja", 9.0765, 7.3986],
  ["Nigeria", "Ogun State", "Abeokuta", 7.1475, 3.3619],
  ["Nigeria", "Oyo State", "Ibadan", 7.3775, 3.947],
  ["Nigeria", "Rivers State", "Port Harcourt", 4.8156, 7.0498],
  ["Nigeria", "Enugu State", "Enugu", 6.4584, 7.5464],
  ["Nigeria", "Kaduna State", "Kaduna", 10.5105, 7.4165],
  ["Nigeria", "Kano State", "Kano", 12.0022, 8.592],
  ["Nigeria", "Edo State", "Benin City", 6.335, 5.6037],
  ["Nigeria", "Kwara State", "Ilorin", 8.4966, 4.5426],
  ["Nigeria", "Plateau State", "Jos", 9.8965, 8.8583],
  ["Nigeria", "Cross River State", "Calabar", 4.9757, 8.3417],
  ["Nigeria", "Akwa Ibom State", "Uyo", 5.0377, 7.9128],
  ["Nigeria", "Imo State", "Owerri", 5.484, 7.0351],
  ["Nigeria", "Delta State", "Warri", 5.516, 5.75],
  ["Nigeria", "Ondo State", "Akure", 7.2571, 5.2058],
  ["Nigeria", "Osun State", "Osogbo", 7.7827, 4.5418],
  ["Nigeria", "Anambra State", "Awka", 6.2104, 7.07],
  ["Nigeria", "Borno State", "Maiduguri", 11.8311, 13.151],
  ["Nigeria", "Sokoto State", "Sokoto", 13.0059, 5.2476],
  ["United Kingdom", "Greater London", "London", 51.5074, -0.1278],
  ["United Kingdom", "Greater Manchester", "Manchester", 53.4808, -2.2426],
  ["United Kingdom", "West Midlands", "Birmingham", 52.4862, -1.8904],
  ["United Kingdom", "Scotland", "Edinburgh", 55.9533, -3.1883],
  ["United Kingdom", "Scotland", "Glasgow", 55.8642, -4.2518],
  ["United Kingdom", "South West", "Bristol", 51.4545, -2.5879],
  ["United States", "California", "San Francisco", 37.7749, -122.4194],
  ["United States", "New York", "New York City", 40.7128, -74.006],
  ["United States", "Washington", "Seattle", 47.6062, -122.3321],
  ["United States", "Texas", "Austin", 30.2672, -97.7431],
  ["United States", "Massachusetts", "Boston", 42.3601, -71.0589],
  ["Germany", "Berlin", "Berlin", 52.52, 13.405],
  ["Germany", "Bavaria", "Munich", 48.1351, 11.582],
  ["Germany", "Hesse", "Frankfurt", 50.1109, 8.6821],
  ["Canada", "Ontario", "Toronto", 43.6532, -79.3832],
  ["Canada", "British Columbia", "Vancouver", 49.2827, -123.1207],
  ["Canada", "Quebec", "Montreal", 45.5019, -73.5674],
];

function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(a));
}

export function findNearestSupportedCity(latitude: number, longitude: number): NearestCity | null {
  let best: NearestCity | null = null;
  for (const [country, region, city, lat, lon] of CITY_CENTRES) {
    const distanceKm = haversineKm(latitude, longitude, lat, lon);
    if (!best || distanceKm < best.distanceKm) best = { country, region, city, distanceKm };
  }
  return best && best.distanceKm <= MAX_DISTANCE_KM ? best : null;
}
