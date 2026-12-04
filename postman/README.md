# Testing the API with Postman

`BOUN-Moodle.postman_collection.json` has 24 requests in 5 folders. It captures
JWTs and created IDs into collection variables, so you can run it top to bottom
(or with the Collection Runner) without copying anything by hand.

## 1. Start the API

The API is not deployed to Cloud Run yet, so point Postman at your machine.
It will talk to the real Cloud SQL database through the Auth Proxy.

1. Start the Cloud SQL Auth Proxy (docs/DEPLOYMENT.md, section 2). It must listen
   on `127.0.0.1:5433`.
2. In the repo root:

   ```powershell
   .\scripts\run-local-cloud.ps1
   ```

   The script reads `.env`, connects as `moodle_app`, and serves
   `http://127.0.0.1:5000`.

## 2. Import the collection

Postman → **Import** → drop `postman/BOUN-Moodle.postman_collection.json`.

Check the collection's **Variables** tab. `baseUrl` defaults to
`http://127.0.0.1:5000`; after the Cloud Run deployment, change it to the
service URL and everything else keeps working.

## 3. Run it

1. **1. Auth → Login (instructor)** — stores `{{instructorToken}}`.
2. **1. Auth → Login (student)** — stores `{{studentToken}}`.
3. Run the other folders in order. They capture `courseId`, `assignmentId`,
   `submissionId`, `announcementId` and `readingItemId` as they go.

Or open the **Collection Runner**, run all folders and watch the tests pass.

## What each folder proves

| Folder | Shows |
|---|---|
| 1. Auth | JWT login for both roles, register, `401` on a wrong password |
| 2. Courses & enrollments | public catalogue `200`, create `201`, duplicate-safe enrol `201/409`, role checks |
| 3. Assignments & submissions | `due_at` parsing, holiday `warnings`, first submit `201` / resubmit `200`, `is_late` |
| 4. Grading & announcements | `PUT` grade `201/200`, grade book, announcement `201` then `204` delete |
| 5. External APIs | Nager.Date holidays (`200`, `502` if it is down) and Open Library add-by-ISBN |

Seed users (password `demo1234`): `admin@bogazici.edu.tr`,
`ayse.yilmaz@bogazici.edu.tr` (instructor), `ali.kaya@std.bogazici.edu.tr` and
`zeynep.demir@std.bogazici.edu.tr` (students).

## Regenerating the collection

`build_collection.py` writes the JSON. If you add an endpoint to `docs/API.md`,
add it here too and run:

```powershell
python postman\build_collection.py
```
