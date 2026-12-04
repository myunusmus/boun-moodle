#!/usr/bin/env bash
# Security demo for the video (owner: Person 2). macOS / Linux, needs curl + jq.
#
# Walks through the Option 2 security features against a running API:
#   1. HTTPS: http:// is redirected, HSTS and security headers on https://
#   2. Registration: role comes from the e-mail domain, other domains -> 400,
#      duplicate -> 409, password stored only as a salted hash
#   3. Login: Bearer JWT; wrong password and unknown e-mail -> identical 401
#   4. Access control: no token -> 401, student on a manager route -> 403,
#      instructor on the same route -> allowed
#
# Usage:
#   scripts/demo_security.sh                          # live Cloud Run URL
#   BASE_URL=http://127.0.0.1:5000 scripts/demo_security.sh   # local (skips HTTPS step)
#
# Step 2 creates one throw-away student account with a timestamped e-mail.
# Seed accounts (password demo1234) must exist: ali.kaya@std..., ayse.yilmaz@...
set -euo pipefail

BASE_URL="${BASE_URL:-https://boun-moodle-64117263827.europe-west1.run.app}"
API="$BASE_URL/api/v1"
PAUSE="${PAUSE:-1}"   # set PAUSE=0 to run without waiting for Enter

step() {
    printf '\n\033[1;36m== %s ==\033[0m\n' "$1"
    if [ "$PAUSE" = "1" ]; then read -r -p "(Enter to run)" _; fi
}
# call METHOD PATH [JSON] [TOKEN]: print "-> STATUS" and the pretty JSON body
call() {
    local method=$1 path=$2 body=${3:-} token=${4:-} args=()
    [ -n "$body" ] && args+=(-H "Content-Type: application/json" -d "$body")
    [ -n "$token" ] && args+=(-H "Authorization: Bearer $token")
    printf '\033[1m%s %s\033[0m\n' "$method" "$path"
    local out status
    out=$(curl -s -w '\n%{http_code}' -X "$method" "${args[@]+"${args[@]}"}" "$API$path")
    status=${out##*$'\n'}
    printf -- '-> %s\n' "$status"
    printf '%s\n' "${out%$'\n'*}" | jq . 2>/dev/null || true
}
login() {  # login EMAIL PASSWORD -> prints the access token
    curl -s -X POST -H "Content-Type: application/json" \
        -d "{\"email\": \"$1\", \"password\": \"$2\"}" "$API/auth/login" | jq -r .access_token
}

# 1. HTTPS --------------------------------------------------------------------
if [[ "$BASE_URL" == https://* ]]; then
    step "1a. Plain HTTP is redirected to HTTPS by Cloud Run"
    curl -sI "http://${BASE_URL#https://}/health" | grep -iE '^(HTTP|location)'
    step "1b. HTTPS response: HSTS + security headers"
    curl -sI "$BASE_URL/health" | grep -iE '^(HTTP|strict-transport|x-content-type|x-frame|referrer-policy)'
else
    echo "BASE_URL is not https://, skipping the HTTPS step."
fi

# 2. Registration -------------------------------------------------------------
EMAIL="demo.$(date +%s)@std.bogazici.edu.tr"
step "2a. Register with a gmail address -> 400 (Boğaziçi domains only)"
call POST /auth/register '{"email": "someone@gmail.com", "password": "secret123", "full_name": "Outsider"}'
step "2b. Register with @std.bogazici.edu.tr -> 201, role is student (client cannot choose)"
call POST /auth/register "{\"email\": \"$EMAIL\", \"password\": \"secret123\", \"full_name\": \"Demo Student\", \"role\": \"admin\"}"
step "2c. Same e-mail again -> 409"
call POST /auth/register "{\"email\": \"$EMAIL\", \"password\": \"secret123\", \"full_name\": \"Demo Student\"}"

# 3. Login --------------------------------------------------------------------
step "3a. Login -> 200 with a Bearer JWT"
call POST /auth/login '{"email": "ali.kaya@std.bogazici.edu.tr", "password": "demo1234"}'
step "3b. Wrong password and unknown e-mail -> the same 401 (no account enumeration)"
call POST /auth/login '{"email": "ali.kaya@std.bogazici.edu.tr", "password": "wrong-password"}'
call POST /auth/login '{"email": "nobody@std.bogazici.edu.tr", "password": "wrong-password"}'

# 4. Access control -----------------------------------------------------------
STUDENT=$(login ali.kaya@std.bogazici.edu.tr demo1234)
TEACHER=$(login ayse.yilmaz@bogazici.edu.tr demo1234)
COURSE='{"code": "CMPE 999", "title": "Security demo", "credits": 3, "term": "2099-Fall", "section": 1}'
step "4a. /auth/me without a token -> 401"
call GET /auth/me
step "4b. /auth/me with the student's token -> 200"
call GET /auth/me "" "$STUDENT"
step "4c. Student creates a course (instructor/admin only) -> 403"
call POST /courses "$COURSE" "$STUDENT"
step "4d. Tampered token (one signature character changed) -> 401"
SIG=${STUDENT##*.}
if [ "${SIG:10:1}" = "A" ]; then NEW=B; else NEW=A; fi
call GET /auth/me "" "${STUDENT%.*}.${SIG:0:10}${NEW}${SIG:11}"
step "4e. Instructor creates the same course -> 201, then deletes it -> 204"
call POST /courses "$COURSE" "$TEACHER"
CID=$(curl -s -H "Authorization: Bearer $TEACHER" "$API/courses?per_page=100" |
      jq -r '.items[] | select(.code == "CMPE 999" and .term == "2099-Fall") | .id' | head -n1)
[ -n "$CID" ] && call DELETE "/courses/$CID" "" "$TEACHER"

printf '\n\033[1;32mDone.\033[0m Next: db/verify_policies.sql as moodle_app and moodle_readonly (docs/DEMO.md §3).\n'
