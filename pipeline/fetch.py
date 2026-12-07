"""Fetch recruiting interventional trials from ClinicalTrials.gov API v2 and cache pages to data/raw/.

Re-running is a no-op for pages already cached (cache is keyed by condition + page number).
"""
import argparse, datetime, gzip, json, pathlib, time
import httpx

API = "https://clinicaltrials.gov/api/v2/studies"
CONDITIONS = {"breast": "breast cancer", "nsclc": "non-small cell lung cancer"}
FIELDS = ",".join([
    "NCTId", "BriefTitle", "OfficialTitle", "OverallStatus", "Phase", "StudyType", "Condition",
    "ConditionMeshTerm", "ConditionMeshId", "ConditionAncestorTerm", "ConditionAncestorId",
    "InterventionName", "InterventionType", "InterventionMeshTerm", "InterventionOtherName",
    "EligibilityCriteria", "MinimumAge", "MaximumAge", "Sex", "HealthyVolunteers",
    "LocationFacility", "LocationCity", "LocationCountry", "LocationStatus", "LocationGeoPoint",
    "LastUpdatePostDate",
])
RAW = pathlib.Path("data/raw")
UA = "trialpath/0.1 (+https://github.com/topics/relate-neo4j-hackathon)"


def fetch_condition(client: httpx.Client, key: str) -> int:
    out = RAW / key
    out.mkdir(parents=True, exist_ok=True)
    token, page, n = None, 0, 0
    while True:
        path = out / f"{page:03d}.json.gz"
        if path.exists():
            data = json.loads(gzip.decompress(path.read_bytes()))
        else:
            params = {
                "query.cond": CONDITIONS[key],
                "filter.overallStatus": "RECRUITING,NOT_YET_RECRUITING",
                "filter.advanced": "AREA[StudyType]INTERVENTIONAL",
                "pageSize": 200, "fields": FIELDS, "format": "json",
            }
            if token:
                params["pageToken"] = token
            for attempt in range(5):
                try:
                    r = client.get(API, params=params)
                    r.raise_for_status()
                    break
                except httpx.HTTPError:
                    if attempt == 4:
                        raise
                    time.sleep(2 ** attempt)
            data = r.json()
            path.write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))
            time.sleep(0.35)  # stay under 3 req/s
        n += len(data.get("studies", []))
        token = data.get("nextPageToken")
        if not token:
            return n
        page += 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", action="append", choices=list(CONDITIONS), default=None)
    args = ap.parse_args()
    manifest_path = pathlib.Path("data/MANIFEST.json")
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    with httpx.Client(headers={"User-Agent": UA}, timeout=60) as client:
        for key in args.cond or list(CONDITIONS):
            n = fetch_condition(client, key)
            manifest.setdefault("fetched", {})[key] = n
            print(f"{key}: {n} studies")
    manifest.setdefault("snapshot_date", datetime.date.today().isoformat())
    manifest_path.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
