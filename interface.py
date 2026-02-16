from pathlib import Path
from flask import Flask, render_template_string, send_from_directory, request, abort
import mysql.connector


# ============================================================
# CONFIGURATION
# ============================================================

DB_NAME = "photo_archive"
IMAGE_FOLDER = Path("photo_archive")

app = Flask(__name__)


# ============================================================
# DATABASE CONNECTION
# ============================================================

def open_database():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        port=3306,
        database=DB_NAME
    )


# ============================================================
# IMAGE LOADING (SEARCH + DATE FILTER)
# ============================================================

def load_images(date_from="", date_to="", search=""):
    connection = open_database()
    cursor = connection.cursor()

    query = """
        SELECT i.id, i.filename, px.datetime_original
        FROM images i
        LEFT JOIN photoexif px ON px.image_id = i.id
        WHERE 1=1
    """

    params = []

    if search.strip():
        query += " AND i.filename LIKE %s"
        params.append(f"%{search.strip()}%")

    if date_from.strip():
        query += " AND SUBSTRING(px.datetime_original,1,10) >= %s"
        params.append(date_from.replace("-", ":"))

    if date_to.strip():
        query += " AND SUBSTRING(px.datetime_original,1,10) <= %s"
        params.append(date_to.replace("-", ":"))

    query += " ORDER BY i.id DESC"

    cursor.execute(query, params)

    rows = cursor.fetchall()
    cursor.close()
    connection.close()

    return [{"id": r[0], "filename": r[1], "date": r[2]} for r in rows]


# ============================================================
# IMAGE FILE SERVING
# ============================================================

@app.route("/images/<filename>")
def serve_image(filename):
    if ".." in filename:
        abort(404)
    return send_from_directory(IMAGE_FOLDER, filename)


# ============================================================
# HOME PAGE 
# ============================================================

@app.route("/")
def index():
    search = request.args.get("search", "")
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")

    images = load_images(date_from, date_to, search)

    return render_template_string("""
<!doctype html>
<html lang="de">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Aegean Archiv</title>

    <style>
        :root{
            --royal:#0b3d91;
            --deep:#062a63;
            --gold:#d4af37;
            --marble:#f9fbff;
            --ink:#0d1b2a;
            --muted:rgba(13,27,42,0.65);
        }

        *{box-sizing:border-box;}

        body{
            margin:0;
            font-family:"Segoe UI", sans-serif;
            background:var(--deep);
            color:var(--ink);
        }

        .window{
            min-height:100vh;
            display:flex;
            flex-direction:column;
            background:var(--marble);
            border-left:12px solid var(--royal);
            border-right:12px solid var(--royal);
        }

        header{
            background:var(--royal);
            color:white;
            padding:35px 20px;
            text-align:center;
            border-bottom:6px solid var(--gold);
        }

        header h1{
            margin:0;
            font-size:46px;
            font-weight:900;
            letter-spacing:2px;
        }

        header p{
            margin-top:8px;
            font-style:italic;
            opacity:0.9;
        }

        form{
            display:flex;
            gap:12px;
            flex-wrap:wrap;
            justify-content:center;
            padding:20px;
            background:white;
            border-bottom:2px solid rgba(0,0,0,0.08);
        }

        input, button{
            padding:12px 14px;
            border-radius:12px;
            border:1px solid rgba(0,0,0,0.18);
            font-size:14px;
        }

        button{
            background:var(--royal);
            color:white;
            font-weight:800;
            cursor:pointer;
            border:2px solid var(--gold);
            transition:0.2s;
        }

        button:hover{
            background:var(--deep);
        }

        main{
            flex:1;
            padding:35px;
            max-width:1300px;
            margin:0 auto;
        }

       
        .grid{
            display:grid;
            grid-template-columns:repeat(4, 1fr);
            gap:22px;
        }

       
        @media (max-width:1100px){
            .grid{ grid-template-columns:repeat(3, 1fr); }
        }
        @media (max-width:800px){
            .grid{ grid-template-columns:repeat(2, 1fr); }
        }
        @media (max-width:520px){
            .grid{ grid-template-columns:1fr; }
        }

        .item{
            background:white;
            padding:18px;
            border-radius:18px;
            border:2px solid rgba(11,61,145,0.15);
            box-shadow:0 10px 25px rgba(0,0,0,0.08);
            transition:0.25s;
        }

        .item:hover{
            border-color:var(--gold);
            transform:translateY(-6px);
        }

        a{
            text-decoration:none;
            color:inherit;
        }

        .filename{
            font-weight:900;
            color:var(--royal);
            word-break:break-word;
        }

        .meta{
            margin-top:6px;
            font-size:13px;
            color:var(--muted);
        }

    </style>
</head>

<body>
<div class="window">

<header>
    <h1>Aegean archive</h1>
    <p>„Wo Erinnerungen wie Marmor für immer bleiben.“</p>
</header>

<form method="get">
    <input name="search" placeholder="Dateiname suchen..."
           value="{{ request.args.get('search','') }}">

    <input type="date" name="from"
           value="{{ request.args.get('from','') }}">

    <input type="date" name="to"
           value="{{ request.args.get('to','') }}">

    <button type="submit">Filtern</button>
</form>

<main>
    <div class="grid">
    {% for img in images %}
        <div class="item">
            <a href="/image/{{ img.id }}">
                <div class="filename">{{ img.filename }}</div>
                <div class="meta">
                    ID {{ img.id }}
                    {% if img.date %}
                        | {{ img.date }}
                    {% endif %}
                </div>
            </a>
        </div>
    {% endfor %}
    </div>
</main>

</div>
</body>
</html>
    """, images=images)


# ============================================================
# IMAGE VIEW PAGE
# ============================================================

@app.route("/image/<int:image_id>")
def show_image(image_id):
    connection = open_database()
    cursor = connection.cursor()

    cursor.execute("SELECT filename FROM images WHERE id=%s", (image_id,))
    row = cursor.fetchone()

    cursor.close()
    connection.close()

    if not row:
        return "Bild nicht gefunden", 404

    filename = row[0]

    return render_template_string("""
<!doctype html>
<html lang="de">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ filename }}</title>

    <style>
        body{
            margin:0;
            font-family:"Segoe UI", sans-serif;
            background:#062a63;
        }

        .window{
            min-height:100vh;
            background:#f9fbff;
            border-left:12px solid #0b3d91;
            border-right:12px solid #0b3d91;
            display:flex;
            flex-direction:column;
        }

        header{
            background:#0b3d91;
            color:white;
            padding:25px;
            text-align:center;
            border-bottom:6px solid #d4af37;
            font-weight:900;
        }

        img{
            flex:1;
            max-width:90%;
            max-height:78vh;
            object-fit:contain;
            margin:30px auto;
            border-radius:18px;
            border:4px solid #0b3d91;
            box-shadow:0 20px 60px rgba(0,0,0,0.25);
        }

        a{
            margin:0 auto 25px;
            display:inline-block;
            padding:12px 22px;
            background:#0b3d91;
            color:white;
            font-weight:900;
            text-decoration:none;
            border-radius:14px;
            border:2px solid #d4af37;
        }

        a:hover{
            background:#062a63;
        }

    </style>
</head>

<body>
<div class="window">

<header>{{ filename }}</header>

<img src="/images/{{ filename }}" alt="Bild">

<a href="/">Zurück zur Galerie</a>

</div>
</body>
</html>
    """, filename=filename)


# ============================================================
# START
# ============================================================

if __name__ == "__main__":
    app.run(debug=True)
