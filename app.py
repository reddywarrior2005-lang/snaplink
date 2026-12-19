
import os
import re
import secrets
import sqlite3
from urllib.parse import urlparse
from flask import Flask, abort, g, redirect, render_template, request

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", secrets.token_hex(32)
)

DATABASE = os.environ.get("DATABASE_PATH", "snaplink.db")
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
AD_HTML = os.environ.get("AD_HTML", "")
AD_SECONDS = max(3, min(30, int(os.environ.get("AD_SECONDS", "5"))))
CPM = float(os.environ.get("ESTIMATED_CPM", "0"))

SMARTLINK = os.environ.get("AD_SMARTLINK", "").strip()

ALIAS_RE = re.compile(r"^[A-Za-z0-9_-]{3,30}$")


def connect():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_err):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    with sqlite3.connect(DATABASE) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS links(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          code TEXT UNIQUE NOT NULL,
          target_url TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS clicks(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          link_id INTEGER NOT NULL REFERENCES links(id),
          clicked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS ad_clicks(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          link_id INTEGER NOT NULL REFERENCES links(id),
          clicked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)


def make_code():
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8]


def short_url(code):
    return f"{BASE_URL or request.host_url.rstrip('/')}/{code}"


@app.context_processor
def inject_globals():
    return {"brand": "SnapLink"}


@app.route("/", methods=["GET", "POST"])
def index():
    short = None
    error = None

    if request.method == "POST":
        target = request.form.get("url", "").strip()
        alias = request.form.get("alias", "").strip()
        parsed = urlparse(target)

        if parsed.scheme not in ("http", "https") or not parsed.netloc or len(target) > 2048:
            error = "Enter a valid http:// or https:// URL (maximum 2048 characters)."

        elif alias and not ALIAS_RE.fullmatch(alias):
            error = "Alias must be 3–30 letters, numbers, hyphens or underscores."

        else:
            code = alias or make_code()

            try:
                connect().execute(
                    "INSERT INTO links(code,target_url) VALUES(?,?)",
                    (code, target)
                )
                connect().commit()
                short = short_url(code)

            except sqlite3.IntegrityError:
                error = "That alias is already in use. Try another."

    recent = connect().execute("""
      SELECT l.code,l.target_url,l.created_at,COUNT(c.id) clicks
      FROM links l
      LEFT JOIN clicks c ON c.link_id=l.id
      GROUP BY l.id
      ORDER BY l.id DESC LIMIT 12
    """).fetchall()

    total = connect().execute(
        "SELECT COUNT(*) n FROM clicks"
    ).fetchone()["n"]

    estimated = total * CPM / 1000

    return render_template(
        "index.html",
        short=short,
        error=error,
        recent=recent,
        total=total,
        estimated=estimated,
        cpm=CPM
    )


@app.route("/<code>")
def visit(code):
    row = connect().execute(
        "SELECT id,target_url FROM links WHERE code=?",
        (code,)
    ).fetchone()

    if not row:
        abort(404)

    connect().execute(
        "INSERT INTO clicks(link_id) VALUES(?)",
        (row["id"],)
    )
    connect().commit()

    return render_template(
        "interstitial.html",
        code=code,
        target=row["target_url"],
        seconds=AD_SECONDS,
        ad_html=AD_HTML
    )


@app.route("/ad-click/<code>")
def ad_click(code):
    row = connect().execute(
        "SELECT id FROM links WHERE code=?",
        (code,)
    ).fetchone()

    if not row:
        abort(404)

    if not SMARTLINK:
        return "Advertisement link is not configured.", 503

    connect().execute(
        "INSERT INTO ad_clicks(link_id) VALUES(?)",
        (row["id"],)
    )
    connect().commit()

    return redirect(SMARTLINK, code=302)


@app.post("/continue/<code>")
def continue_link(code):
    row = connect().execute(
        "SELECT target_url FROM links WHERE code=?",
        (code,)
    ).fetchone()

    if not row:
        abort(404)

    target = row["target_url"]
    parsed = urlparse(target)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        abort(400)

    return redirect(target, code=302)


@app.route("/stats")
def stats():
    db = connect()

    rows = db.execute("""
      SELECT l.code,l.target_url,l.created_at,
      COUNT(c.id) clicks
      FROM links l
      LEFT JOIN clicks c ON c.link_id=l.id
      GROUP BY l.id
      ORDER BY l.id DESC
    """).fetchall()

    total = db.execute(
        "SELECT COUNT(*) n FROM clicks"
    ).fetchone()["n"]

    ad_total = db.execute(
        "SELECT COUNT(*) n FROM ad_clicks"
    ).fetchone()["n"]

    today_ads = db.execute("""
      SELECT COUNT(*) n FROM ad_clicks
      WHERE date(clicked_at)=date('now')
    """).fetchone()["n"]

    month_ads = db.execute("""
      SELECT COUNT(*) n FROM ad_clicks
      WHERE strftime('%Y-%m',clicked_at)=strftime('%Y-%m','now')
    """).fetchone()["n"]

    estimated = total * CPM / 1000

    daily_ads = db.execute("""
      SELECT date(clicked_at) day, COUNT(*) clicks
      FROM ad_clicks
      GROUP BY date(clicked_at)
      ORDER BY day DESC LIMIT 30
    """).fetchall()

    return render_template(
        "stats.html",
        rows=rows,
        total=total,
        estimated=estimated,
        cpm=CPM,
        ad_total=ad_total,
        today_ads=today_ads,
        month_ads=month_ads,
        daily_ads=daily_ads
    )


@app.errorhandler(404)
def missing(_e):
    return render_template(
        "error.html",
        heading="Link not found",
        message="This link may be invalid or deleted."
    ), 404


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False
    )
