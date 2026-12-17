"""Load Bluffmas Bronco entries into the named Firestore database.

CSV columns used:
  - customer name
  - email (id when present)
  - phone (id when email is blank)
  - total entries (drawing lines for that person)

Source is always "gotbluff". Duplicate emails/phones are merged and their
total entries are summed.
"""

import csv
import subprocess
from pathlib import Path

from google.cloud import firestore
from google.oauth2.credentials import Credentials

from config import DATABASE, PROJECT

CSV_PATH = Path(
    "/Users/dylanguzman/.cursor/projects/Users-dylanguzman-Desktop-NECTI-CLIENTS-PREMIER-IKON"
    "/attachments/221448e4-ebdf-4252-96af-c713f5b352bb/CLEAND_DATA_FILLED.csv"
)
CHUNK_ROWS = 400
GOTBLUFF = "gotbluff"
TITLE = "Bluffmas Bronco Giveaway"


def client():
    token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return firestore.Client(project=PROJECT, database=DATABASE, credentials=Credentials(token))


def entry_count(value):
    try:
        count = int(float(str(value).replace(",", "").strip()))
    except (TypeError, ValueError):
        return 0
    return count if count > 0 else 0


def gotbluff_rows():
    order = []
    totals = {}
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as handle:
        for record in csv.DictReader(handle):
            count = entry_count(record.get("total entries"))
            email = (record.get("email") or "").strip()
            phone = (record.get("phone") or "").strip()
            name = (record.get("customer name") or "").strip()
            if count <= 0:
                continue
            if email:
                ident = email
                key = email.casefold()
            elif phone:
                ident = phone
                key = f"phone:{phone}"
            else:
                continue
            row = totals.get(key)
            if row is None:
                row = {"id": ident, "entries": 0, "name": "", "phone": ""}
                totals[key] = row
                order.append(key)
            row["entries"] += count
            if name and not row["name"]:
                row["name"] = name
            if phone and not row["phone"]:
                row["phone"] = phone
            if email and row["id"] != email:
                row["id"] = email
    return [
        {
            "id": totals[key]["id"],
            "name": totals[key]["name"],
            "phone": totals[key]["phone"],
            "source": GOTBLUFF,
            "entries": totals[key]["entries"],
        }
        for key in order
    ]


def wipe(db, collection):
    removed = 0
    while True:
        docs = list(db.collection(collection).limit(400).stream())
        if not docs:
            return removed
        batch = db.batch()
        for doc in docs:
            batch.delete(doc.reference)
        batch.commit()
        removed += len(docs)


def write_chunks(db, source, rows):
    written = 0
    batch = db.batch()
    pending = 0
    for index in range(0, len(rows), CHUNK_ROWS):
        chunk = rows[index : index + CHUNK_ROWS]
        ref = db.collection("runs").document(f"gotbluff-{index // CHUNK_ROWS:05d}")
        batch.set(
            ref,
            {
                "source": source,
                "index": index // CHUNK_ROWS,
                "rows": [
                    {
                        "id": row["id"],
                        "name": row.get("name", ""),
                        "source": row.get("source", source),
                        "entries": row["entries"],
                    }
                    for row in chunk
                ],
            },
        )
        pending += 1
        written += 1
        if pending == 25:
            batch.commit()
            batch = db.batch()
            pending = 0
            print(f"  wrote {written} chunks for {source}")
    if pending:
        batch.commit()
    return written


def main():
    if not CSV_PATH.exists():
        raise SystemExit(f"CSV not found: {CSV_PATH}")

    gotbluff = gotbluff_rows()
    gotbluff_lines = sum(row["entries"] for row in gotbluff)
    print(f"gotbluff ids {len(gotbluff):,} lines {gotbluff_lines:,}")
    print(f"total lines {gotbluff_lines:,}")

    db = client()
    print(f"clearing previous data in {DATABASE}")
    print(f"removed {wipe(db, 'runs')} old chunks")
    gotbluff_chunks = write_chunks(db, GOTBLUFF, gotbluff)
    db.collection("meta").document("summary").set(
        {
            "title": TITLE,
            "multiplier": 1,
            "totalLines": gotbluff_lines,
            "gotbluffLines": gotbluff_lines,
            "spinQuestLines": 0,
            "gotbluffIds": len(gotbluff),
            "spinQuestIds": 0,
            "files": [
                {
                    "id": GOTBLUFF,
                    "label": "Gotbluff",
                    "lines": gotbluff_lines,
                    "rule": "email or phone, total entries as lines",
                }
            ],
        }
    )
    print(f"stored {gotbluff_chunks} chunks in {DATABASE}")
    print(f"title set to {TITLE}")


if __name__ == "__main__":
    main()
