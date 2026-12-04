"""Generate postman/BOUN-Moodle.postman_collection.json (kept in sync with docs/API.md)."""
import json
from pathlib import Path

BASE = "{{baseUrl}}/api/v1"


def test(*lines):
    return [{"listen": "test", "script": {"type": "text/javascript", "exec": list(lines)}}]


def req(name, method, path, auth="instructor", body=None, tests=None):
    r = {
        "name": name,
        "request": {
            "method": method,
            "header": [{"key": "Content-Type", "value": "application/json"}],
            "url": f"{BASE}{path}",
        },
    }
    if auth:
        r["request"]["auth"] = {
            "type": "bearer",
            "bearer": [{"key": "token", "value": "{{%sToken}}" % auth, "type": "string"}],
        }
    if body is not None:
        r["request"]["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2, ensure_ascii=False),
            "options": {"raw": {"language": "json"}},
        }
    if tests:
        r["event"] = tests
    return r


login_tests = lambda var: test(
    'pm.test("200 OK", () => pm.response.to.have.status(200));',
    "if (pm.response.code === 200) {",
    f'    pm.collectionVariables.set("{var}", pm.response.json().access_token);',
    "}",
)

collection = {
    "info": {
        "_postman_id": "b0b0d15e-0000-4000-8000-b0unmoodle001",
        "name": "BOUN Moodle API",
        "description": (
            "REST API for the BOUN Moodle project. Run 'Login (instructor)' and "
            "'Login (student)' first: they store the JWTs in collection variables "
            "used by every other request. IDs created by POST requests are captured "
            "automatically. Point {{baseUrl}} at http://127.0.0.1:5000 locally or at "
            "the Cloud Run URL after deployment. Demo data: seed users, password "
            "demo1234."
        ),
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [
        {"key": "baseUrl", "value": "http://127.0.0.1:5000"},
        {"key": "instructorToken", "value": ""},
        {"key": "studentToken", "value": ""},
        {"key": "courseId", "value": "1"},
        {"key": "assignmentId", "value": ""},
        {"key": "submissionId", "value": ""},
        {"key": "announcementId", "value": ""},
        {"key": "readingItemId", "value": ""},
        {"key": "isbn", "value": "9781449373320"},
    ],
    "item": [
        {
            "name": "1. Auth",
            "item": [
                req("Login (instructor)", "POST", "/auth/login", auth=None,
                    body={"email": "ayse.yilmaz@bogazici.edu.tr", "password": "demo1234"},
                    tests=login_tests("instructor")),
                req("Login (student)", "POST", "/auth/login", auth=None,
                    body={"email": "ali.kaya@std.bogazici.edu.tr", "password": "demo1234"},
                    tests=login_tests("student")),
                req("Me (instructor)", "GET", "/auth/me",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));',
                               'pm.test("role is instructor", () => pm.expect(pm.response.json().role).to.eql("instructor"));')),
                req("Register (new student)", "POST", "/auth/register", auth=None,
                    body={"email": "new.student@std.bogazici.edu.tr",
                          "password": "demo1234", "full_name": "New Student",
                          "student_no": "2022400099"},
                    tests=test('pm.test("201 Created or 409 duplicate", () => pm.expect([201, 409]).to.include(pm.response.code));')),
                req("Login with wrong password -> 401", "POST", "/auth/login", auth=None,
                    body={"email": "ayse.yilmaz@bogazici.edu.tr", "password": "wrong-password"},
                    tests=test('pm.test("401", () => pm.response.to.have.status(401));')),
            ],
        },
        {
            "name": "2. Courses & enrollments",
            "item": [
                req("List courses (public)", "GET", "/courses", auth=None,
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));',
                               "const b = pm.response.json();",
                               "if (b.items && b.items.length) { pm.collectionVariables.set('courseId', b.items[0].id); }")),
                req("Create course", "POST", "/courses",
                    body={"code": "CMPE 451", "title": "Software Engineering", "term": "2026-Fall"},
                    tests=test('pm.test("201 Created", () => pm.response.to.have.status(201));',
                               "if (pm.response.code === 201) { pm.collectionVariables.set('courseId', pm.response.json().id); }")),
                req("Get course", "GET", "/courses/{{courseId}}",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("Enroll myself (student)", "POST", "/courses/{{courseId}}/enrollments", auth="student",
                    tests=test('pm.test("201 or 409 already enrolled", () => pm.expect([201, 409]).to.include(pm.response.code));')),
                req("List enrollments (manager)", "GET", "/courses/{{courseId}}/enrollments",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("My courses", "GET", "/users/me/courses", auth="student",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
            ],
        },
        {
            "name": "3. Assignments & submissions",
            "item": [
                req("Create assignment", "POST", "/courses/{{courseId}}/assignments",
                    body={"title": "Homework 1", "due_at": "2026-12-20T23:59:00+03:00",
                          "description": "Chapter 1 exercises", "max_points": 100},
                    tests=test('pm.test("201 Created", () => pm.response.to.have.status(201));',
                               "if (pm.response.code === 201) { pm.collectionVariables.set('assignmentId', pm.response.json().id); }",
                               "pm.test('has warnings list', () => pm.expect(pm.response.json().warnings).to.be.an('array'));")),
                req("List assignments", "GET", "/courses/{{courseId}}/assignments", auth="student",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("Submit (student)", "POST", "/assignments/{{assignmentId}}/submissions", auth="student",
                    body={"content": "My answers to chapter 1."},
                    tests=test('pm.test("201 first / 200 resubmit", () => pm.expect([200, 201]).to.include(pm.response.code));',
                               "pm.collectionVariables.set('submissionId', pm.response.json().id);")),
                req("List submissions (manager)", "GET", "/assignments/{{assignmentId}}/submissions",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
            ],
        },
        {
            "name": "4. Grading & announcements",
            "item": [
                req("Grade submission", "PUT", "/submissions/{{submissionId}}/grade",
                    body={"points": 88, "feedback": "Good work."},
                    tests=test('pm.test("201 created / 200 updated", () => pm.expect([200, 201]).to.include(pm.response.code));')),
                req("Course grade book", "GET", "/courses/{{courseId}}/grades",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("Create announcement", "POST", "/courses/{{courseId}}/announcements",
                    body={"title": "Welcome", "body": "First lecture is Monday 10:00."},
                    tests=test('pm.test("201 Created", () => pm.response.to.have.status(201));',
                               "if (pm.response.code === 201) { pm.collectionVariables.set('announcementId', pm.response.json().id); }")),
                req("List announcements", "GET", "/courses/{{courseId}}/announcements", auth="student",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("Delete announcement", "DELETE", "/announcements/{{announcementId}}",
                    tests=test('pm.test("204 No Content", () => pm.response.to.have.status(204));')),
            ],
        },
        {
            "name": "5. External APIs",
            "item": [
                req("Turkish holidays (Nager.Date)", "GET", "/calendar/holidays?year=2026", auth=None,
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));',
                               "pm.test('holidays returned', () => pm.expect(pm.response.json().holidays).to.be.an('array'));")),
                req("Add book by ISBN (Open Library)", "POST", "/courses/{{courseId}}/reading-list",
                    body={"isbn": "{{isbn}}"},
                    tests=test('pm.test("201 Created", () => pm.response.to.have.status(201));',
                               "if (pm.response.code === 201) { pm.collectionVariables.set('readingItemId', pm.response.json().id); }")),
                req("List reading list", "GET", "/courses/{{courseId}}/reading-list", auth="student",
                    tests=test('pm.test("200 OK", () => pm.response.to.have.status(200));')),
                req("Delete reading list item", "DELETE", "/courses/{{courseId}}/reading-list/{{readingItemId}}",
                    tests=test('pm.test("204 No Content", () => pm.response.to.have.status(204));')),
            ],
        },
    ],
}

out = Path(__file__).resolve().parent / "BOUN-Moodle.postman_collection.json"
out.write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(out)
