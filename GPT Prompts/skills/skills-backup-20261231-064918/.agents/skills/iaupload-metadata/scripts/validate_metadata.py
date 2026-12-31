import json
import os
import sys

EXPECTED_CREATOR = "Feureau"
EXPECTED_LICENSE = "GPLv3"
EXPECTED_LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"


def validate_directory(base: str) -> int:
    if not os.path.isdir(base):
        print(f"ERROR: Directory not found: {base}")
        return 1

    folders = [d for d in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, d))]
    errors = []

    for d in folders:
        p = os.path.join(base, d, "metadata.json")
        if not os.path.exists(p):
            errors.append(f"Missing metadata.json in: {d}")
            continue
        try:
            with open(p, "r", encoding="utf-8") as f:
                meta = json.load(f)
            date = meta.get("date", "")
            title = meta.get("title", "")
            creator = meta.get("creator", "")
            lic = meta.get("license", "")
            lic_url = meta.get("licenseurl", "")
            mediatype = meta.get("mediatype", "")
            desc = meta.get("description", "")
            sub = meta.get("subject", [])

            if not date:
                errors.append(f"{d}: Date is empty")
            elif not title.startswith(date):
                errors.append(f"{d}: Title '{title}' does not start with date '{date}'")
            if creator != EXPECTED_CREATOR:
                errors.append(f"{d}: Creator is '{creator}', expected '{EXPECTED_CREATOR}'")
            if lic != EXPECTED_LICENSE:
                errors.append(f"{d}: License is '{lic}', expected '{EXPECTED_LICENSE}'")
            if lic_url != EXPECTED_LICENSE_URL:
                errors.append(f"{d}: Licenseurl is '{lic_url}', expected '{EXPECTED_LICENSE_URL}'")
            if mediatype not in ("movies", "texts"):
                errors.append(f"{d}: Mediatype is '{mediatype}', expected 'movies' or 'texts'")
            if not desc or len(desc) < 20:
                errors.append(f"{d}: Description too short or missing")
            if not isinstance(sub, list) or len(sub) < 3:
                errors.append(f"{d}: Subjects must be a list of at least 3 tags")
        except Exception as e:
            errors.append(f"{d}: Exception parsing JSON: {e}")

    print(f"Total folders validated: {len(folders)}")
    print(f"Total errors: {len(errors)}")
    for err in errors:
        print(f"  ERROR: {err}")
    if not errors:
        for d in folders:
            with open(os.path.join(base, d, "metadata.json"), "r", encoding="utf-8") as f:
                mt = json.load(f).get("mediatype", "")
            print(f"  OK: {d} -> {mt}")
        print("ALL METADATA FILES PASSED VERIFICATION WITH ZERO ERRORS!")
    return 1 if errors else 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else r"e:\toupload"
    sys.exit(validate_directory(target))
