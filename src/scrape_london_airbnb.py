import os
import requests
import json
import time
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import threading

# ==================== Configuration ====================
# Airbnb's public web API key (the same value the public airbnb.com site sends;
# it is not a personal secret). Provide it via an environment variable so no
# key string is committed:  export AIRBNB_API_KEY="..."
API_KEY = os.environ.get("AIRBNB_API_KEY")
if not API_KEY:
    raise SystemExit("Set the AIRBNB_API_KEY environment variable before running.")
MAX_WORKERS = 20
OUTPUT_FILE = "london_reviews.jsonl"
LISTINGS_FILE = "london_listings.json"
# ==============================================

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    "X-Airbnb-Api-Key": API_KEY,
    "Content-Type": "application/json",
}

write_lock = threading.Lock()
stats = {"listings": 0, "reviews": 0, "errors": 0}

# ==================== Step 1: Search all listings ====================
def make_search_body(cursor=None):
    cursor_val = cursor or "eyJzZWN0aW9uX29mZnNldCI6MCwiaXRlbXNfb2Zmc2V0IjowLCJ2ZXJzaW9uIjoxfQ=="
    search_request = {
        "cursor": cursor_val,
        "metadataOnly": False,
        "requestedPageType": "STAYS_SEARCH",
        "treatmentFlags": [
            "feed_map_decouple_m11_treatment",
            "recommended_amenities_2024_treatment_b",
            "filter_redesign_2024_treatment",
            "filter_reordering_2024_roomtype_treatment",
            "p2_category_bar_removal_treatment",
            "selected_filters_2024_treatment",
            "recommended_filters_2024_treatment_b",
            "m13_search_input_phase2_treatment",
            "m13_search_input_services_enabled",
            "m13_2025_experiences_p2_treatment"
        ],
        "maxMapItems": 9999,
        "rawParams": [
            {"filterName": "cdnCacheSafe",              "filterValues": ["false"]},
            {"filterName": "channel",                   "filterValues": ["EXPLORE"]},
            {"filterName": "disableAutoTranslation",    "filterValues": ["true"]},
            {"filterName": "federatedSearchSessionId",  "filterValues": ["4d8d1f64-e3e7-4ab5-a132-4705f486f5f3"]},
            {"filterName": "flexibleTripLengths",       "filterValues": ["one_week"]},
            {"filterName": "itemsPerGrid",              "filterValues": ["18"]},
            {"filterName": "monthlyEndDate",            "filterValues": ["2026-07-01"]},
            {"filterName": "monthlyLength",             "filterValues": ["3"]},
            {"filterName": "monthlyStartDate",          "filterValues": ["2026-04-01"]},
            {"filterName": "placeId",                   "filterValues": ["ChIJdd4hrwug2EcRmSrV3Vo6llI"]},
            {"filterName": "priceFilterInputType",      "filterValues": ["2"]},
            {"filterName": "query",                     "filterValues": ["London"]},
            {"filterName": "refinementPaths",           "filterValues": ["/homes"]},
            {"filterName": "screenSize",                "filterValues": ["small"]},
            {"filterName": "tabId",                     "filterValues": ["home_tab"]},
            {"filterName": "version",                   "filterValues": ["1.8.8"]}
        ]
    }
    return {
        "operationName": "StaysSearch",
        "variables": {
            "staysSearchRequest": search_request,
            "staysMapSearchRequestV2": {**search_request},
            "isLeanTreatment": False,
            "aiSearchEnabled": False,
            "skipExtendedSearchParams": False,
        },
        "extensions": {
            "persistedQuery": {
                "version": 1,
                "sha256Hash": "9a666865ed315dbaf50ea96397e7173c52348313d9c848bbe7d8fa37fed0012f"
            }
        }
    }

def get_all_listing_ids(max_pages=300):
    url = "https://www.airbnb.co.uk/api/v3/StaysSearch/9a666865ed315dbaf50ea96397e7173c52348313d9c848bbe7d8fa37fed0012f"
    listing_ids = set()
    cursor = None
    page = 0

    while page < max_pages:
        page += 1
        print(f"[Search] Page {page}, collected {len(listing_ids)} listings so far...")

        try:
            body = make_search_body(cursor)
            resp = requests.post(url, headers=headers, json=body, timeout=15)
            data = resp.json()

            results = data["data"]["presentation"]["staysSearch"]

            # Extract listing ID + name from searchResults
            search_results = results["results"]["searchResults"]
            names = {}
            for item in search_results:
                dl = item.get("demandStayListing", {})
                lid = dl.get("id")
                name = item.get("title", "")
                if lid:
                    names[str(lid)] = name

            # Extract listingId from staysInViewport (most accurate)
            viewport = results["mapResults"]["staysInViewport"]
            for item in viewport:
                lid = str(item.get("listingId", ""))
                if lid:
                    listing_ids.add((lid, names.get(lid, "")))

            # Pagination
            cursor = results["results"]["paginationInfo"].get("nextPageCursor")
            if not cursor:
                print("[Search] Reached the last page")
                break

            time.sleep(1)

        except Exception as e:
            print(f"[Search] Error: {e}")
            stats["errors"] += 1
            time.sleep(3)

    return [{"id": lid, "name": name} for lid, name in listing_ids]

# ==================== Step 2: Fetch reviews ====================
def encode_listing_id(raw_id):
    plain = f"StayListing:{raw_id}"
    return base64.b64encode(plain.encode()).decode()

def get_reviews_for_listing(listing_info):
    raw_id = listing_info["id"]
    encoded_id = encode_listing_id(raw_id)
    url = "https://www.airbnb.co.uk/api/v3/StaysPdpReviewsQuery/2ed951bfedf71b87d9d30e24a419e15517af9fbed7ac560a8d1cc7feadfa22e6"

    all_reviews = []
    offset = 0
    limit = 24

    while True:
        params = {
            "operationName": "StaysPdpReviewsQuery",
            "locale": "en-GB",
            "currency": "GBP",
            "variables": json.dumps({
                "id": encoded_id,
                "pdpReviewsRequest": {
                    "fieldSelector": "for_p3_translation_only",
                    "forPreview": False,
                    "limit": limit,
                    "offset": str(offset),
                    "showingTranslationButton": False,
                    "first": limit,
                    "sortingPreference": "BEST_QUALITY",
                    "amenityFilters": None
                }
            }),
            "extensions": json.dumps({
                "persistedQuery": {
                    "version": 1,
                    "sha256Hash": "2ed951bfedf71b87d9d30e24a419e15517af9fbed7ac560a8d1cc7feadfa22e6"
                }
            })
        }

        try:
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            data = resp.json()
            reviews = (data.get("data", {})
                          .get("presentation", {})
                          .get("stayProductDetailPage", {})
                          .get("reviews", {})
                          .get("reviews", []))

            if not reviews:
                break

            for r in reviews:
                all_reviews.append({
                    "listing_id": raw_id,
                    "listing_name": listing_info["name"],
                    "review_id": r.get("id", ""),
                    "reviewer": r.get("reviewer", {}).get("firstName", ""),
                    "date": r.get("createdAt", "")[:10],
                    "rating": r.get("rating", ""),
                    "comments": r.get("comments", ""),
                    "language": r.get("language", ""),
                    "scraped_at": datetime.utcnow().isoformat(),
                })

            offset += limit
            if len(reviews) < limit:
                break
            time.sleep(0.5)

        except Exception as e:
            stats["errors"] += 1
            break

    return all_reviews

def process_listing(listing_info):
    reviews = get_reviews_for_listing(listing_info)
    if reviews:
        with write_lock:
            with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                for r in reviews:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            stats["listings"] += 1
            stats["reviews"] += len(reviews)
            print(f"  Done: {listing_info['name'][:30]} | {len(reviews)} reviews | Total {stats['reviews']}")
    return len(reviews)

# ==================== Main ====================
if __name__ == "__main__":
    print("=" * 50)
    print("Airbnb London Review Scraper")
    print("=" * 50)

    # Load already completed listings
    import os
    done_ids = set()
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                done_ids.add(r["listing_id"])
        print(f"Found {len(done_ids)} existing listings, skipping...")

    # Search for listings
    print("\n[Step 1] Searching London listings...")
    listings = get_all_listing_ids(max_pages=300)
    print(f"Found {len(listings)} listings in total")

    # Filter out already completed listings
    listings = [l for l in listings if l["id"] not in done_ids]
    print(f"After filtering, {len(listings)} listings remaining to scrape\n")

    with open(LISTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(listings, f, indent=2, ensure_ascii=False)

    print(f"[Step 2] Fetching reviews in parallel ({MAX_WORKERS} threads)...")
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(process_listing, l): l for l in listings}
        for future in as_completed(futures):
            pass

    print("\n" + "=" * 50)
    print(f"Done! Listings: {stats['listings']}, Reviews: {stats['reviews']}, Errors: {stats['errors']}")
    print(f"Output file: {OUTPUT_FILE}")
