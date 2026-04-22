import os
import time
from functools import wraps

import boto3
import jwt
from boto3.dynamodb.conditions import Attr, Key
from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)

START_TIME = time.time()
REQUEST_COUNTS = {
    "total": 0,
    "2xx": 0,
    "4xx": 0,
    "5xx": 0,
}

JWT_SECRET = os.getenv("JWT_SECRET", "secret123")
JWT_ALG = "HS256"
AWS_REGION = os.getenv("AWS_REGION", "us-west-2")
TABLE_NAME = os.getenv("DYNAMODB_TABLE", "arxiv-papers")
PORT = int(os.getenv("PORT", "8080"))

USERS = {
    "admin": "password",
    "student": "student123",
}

CATEGORIES = ["cs.LG", "cs.CL", "cs.AI", "cs.CV", "cs.RO"]


def table():
    dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    return dynamodb.Table(TABLE_NAME)


@app.before_request
def before_request():
    REQUEST_COUNTS["total"] += 1


@app.after_request
def after_request(response):
    code = response.status_code

    if 200 <= code < 300:
        REQUEST_COUNTS["2xx"] += 1
    elif 400 <= code < 500:
        REQUEST_COUNTS["4xx"] += 1
    elif 500 <= code < 600:
        REQUEST_COUNTS["5xx"] += 1

    return response


def make_token(username):
    payload = {
        "sub": username,
        "iat": int(time.time())
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth = request.headers.get("Authorization", "")

        if not auth.startswith("Bearer "):
            return jsonify({"error": "missing token"}), 401

        token = auth.split(" ", 1)[1].strip()

        try:
            jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        except jwt.InvalidTokenError:
            return jsonify({"error": "invalid token"}), 401

        return fn(*args, **kwargs)

    return wrapper


def normalize_paper(item):
    if not item:
        return None

    p = dict(item)

    authors = p.get("authors")
    if isinstance(authors, str):
        p["authors"] = [x.strip() for x in authors.split(",") if x.strip()]
    elif authors is None:
        p["authors"] = []

    categories = p.get("categories")
    if isinstance(categories, str):
        p["categories"] = [x.strip() for x in categories.replace("|", ",").split(",") if x.strip()]
    elif categories is None:
        cat = p.get("category")
        p["categories"] = [cat] if cat else []

    return p


def get_stats_payload():
    return {
        "status": "ok",
        "region": AWS_REGION,
        "table": TABLE_NAME,
        "uptime_seconds": int(time.time() - START_TIME),
        "requests": REQUEST_COUNTS,
    }


def get_papers_by_category(category, limit=20):
    try:
        resp = table().query(
            IndexName="category-index",
            KeyConditionExpression=Key("category").eq(category),
            Limit=limit,
        )
        items = resp.get("Items", [])
        if items:
            return [normalize_paper(x) for x in items]
    except Exception:
        pass

    try:
        resp = table().scan(
            FilterExpression=Attr("category").eq(category)
        )
        items = resp.get("Items", [])
        if items:
            return [normalize_paper(x) for x in items[:limit]]
    except Exception:
        pass

    try:
        resp = table().scan()
        items = resp.get("Items", [])
        out = []

        for item in items:
            cats = item.get("categories", item.get("category", []))

            if isinstance(cats, str):
                if category in cats:
                    out.append(normalize_paper(item))
            elif isinstance(cats, list):
                if category in cats:
                    out.append(normalize_paper(item))

            if len(out) >= limit:
                break

        return out
    except Exception:
        return []


def get_paper(arxiv_id):
    try:
        resp = table().get_item(Key={"arxiv_id": arxiv_id})
        item = resp.get("Item")
        if item:
            return normalize_paper(item)
    except Exception:
        pass

    try:
        resp = table().scan(
            FilterExpression=Attr("arxiv_id").eq(arxiv_id)
        )
        items = resp.get("Items", [])
        if items:
            return normalize_paper(items[0])
    except Exception:
        pass

    return None


def get_papers_by_keyword(keyword, limit=20):
    try:
        resp = table().scan(
            FilterExpression=(
                Attr("title").contains(keyword) |
                Attr("abstract").contains(keyword) |
                Attr("authors").contains(keyword)
            )
        )
        items = resp.get("Items", [])[:limit]
        return [normalize_paper(x) for x in items]
    except Exception:
        return []


@app.route("/")
def home_page():
    return redirect(url_for("papers_page"))


@app.route("/papers")
def papers_page():
    category = request.args.get("category", "cs.LG")
    papers = get_papers_by_category(category, limit=20)

    return render_template(
        "papers.html",
        categories=CATEGORIES,
        selected_category=category,
        papers=papers,
    )


@app.route("/papers/<arxiv_id>")
def detail_page(arxiv_id):
    paper = get_paper(arxiv_id)

    if not paper:
        return "<h1>404</h1><p>Paper not found</p>", 404

    return render_template("detail.html", paper=paper)


@app.route("/search")
def search_page():
    q = request.args.get("q", "").strip()
    papers = []

    if q:
        papers = get_papers_by_keyword(q, limit=20)

    return render_template("search.html", query=q, papers=papers)


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats_payload())


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")

    if USERS.get(username) != password:
        return jsonify({"error": "invalid credentials"}), 401

    return jsonify({"token": make_token(username)})


@app.route("/api/papers")
@require_auth
def api_papers():
    category = request.args.get("category", "cs.LG")
    limit = int(request.args.get("limit", "20"))
    papers = get_papers_by_category(category, limit=limit)

    return jsonify({"papers": papers})


@app.route("/api/papers/<arxiv_id>")
@require_auth
def api_paper(arxiv_id):
    paper = get_paper(arxiv_id)

    if not paper:
        return jsonify({"error": "paper not found"}), 404

    return jsonify(paper)


@app.route("/api/papers/keyword/<keyword>")
@require_auth
def api_papers_keyword(keyword):
    limit = int(request.args.get("limit", "20"))
    papers = get_papers_by_keyword(keyword, limit=limit)

    return jsonify({"papers": papers})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)