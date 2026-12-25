from flask import Flask, render_template, request, redirect, url_for, session, g, flash,Response
import psycopg2
from psycopg2.extras import RealDictCursor
import cloudinary
import cloudinary.uploader
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'kunci_rahasia_umkm_desa_sangat_aman')

# Kredensial Admin (bisa diatur lewat Environment Variables di Vercel atau pakai default ini)
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'password123')

# Konfigurasi Cloudinary dari Environment Variables Vercel
cloudinary.config(
    cloud_name=os.environ.get('CLOUDINARY_CLOUD_NAME'),
    api_key=os.environ.get('CLOUDINARY_API_KEY'),
    api_secret=os.environ.get('CLOUDINARY_API_SECRET'),
    secure=True
)

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        database_url = os.environ.get('DATABASE_URL')
        if not database_url:
            raise RuntimeError("DATABASE_URL belum diatur di Environment Variables!")
        # Memastikan kompatibilitas URL postgres:// vs postgresql://
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        db = g._database = psycopg2.connect(database_url, cursor_factory=RealDictCursor)
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def upload_to_cloudinary(file_storage, folder_name="umkm_desa_kolor"):
    """Mengunggah file gambar ke Cloudinary dan mengembalikan URL HTTPS-nya."""
    if not file_storage or file_storage.filename == '':
        return None
    result = cloudinary.uploader.upload(
        file_storage,
        folder=folder_name,
        resource_type="image"
    )
    return result.get('secure_url')

def delete_from_cloudinary(image_url):
    """Menghapus gambar lama dari Cloudinary berdasarkan URL-nya."""
    if not image_url or 'res.cloudinary.com' not in image_url:
        return
    try:
        # Ekstrak public_id dari URL Cloudinary (contoh: umkm_desa_kolor/namafile)
        parts = image_url.split('/upload/')
        if len(parts) == 2:
            path_part = parts[1]
            # Hilangkan versi seperti v1234567890/
            if path_part.startswith('v') and '/' in path_part:
                path_part = path_part.split('/', 1)[1]
            public_id = os.path.splitext(path_part)[0]
            cloudinary.uploader.destroy(public_id)
    except Exception:
        pass

def init_db():
    """Membuat tabel dan data awal otomatis di Supabase jika belum ada."""
    if not os.environ.get('DATABASE_URL'):
        return
    with app.app_context():
        db = get_db()
        cursor = db.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                welcome_text TEXT NOT NULL,
                bg_image TEXT,
                body_bg TEXT,
                footer_logo TEXT,
                footer_title TEXT,
                footer_desc TEXT,
                about_title TEXT,
                about_text TEXT,
                about_vision TEXT,
                feat1_icon TEXT, feat1_title TEXT, feat1_desc TEXT,
                feat2_icon TEXT, feat2_title TEXT, feat2_desc TEXT,
                feat3_icon TEXT, feat3_title TEXT, feat3_desc TEXT,
                contact_address TEXT,
                contact_whatsapp TEXT,
                contact_email TEXT,
                contact_instagram TEXT
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stores (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                whatsapp TEXT NOT NULL,
                photo_url TEXT NOT NULL
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS activities (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                photo_url TEXT NOT NULL
            )
        ''')

        cursor.execute("SELECT COUNT(*) AS total FROM settings")
        row = cursor.fetchone()
        if row['total'] == 0:
            default_bg = "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=1920&q=80"
            cursor.execute('''
                INSERT INTO settings (
                    title, welcome_text, bg_image, body_bg,
                    footer_logo, footer_title, footer_desc,
                    about_title, about_text, about_vision,
                    feat1_icon, feat1_title, feat1_desc,
                    feat2_icon, feat2_title, feat2_desc,
                    feat3_icon, feat3_title, feat3_desc,
                    contact_address, contact_whatsapp, contact_email, contact_instagram
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (
                "Portal UMKM Desa Kolor",
                "Selamat datang di etalase digital UMKM kebanggaan desa kami. Mari dukung produk lokal!",
                default_bg,
                "",
                "",
                "Program Kerja KKN-T UNIBA MADURA Kelompok 87 Desa Kolor",
                "Portal Etalase Digital UMKM Desa Kolor sebagai wujud pengabdian dan pemberdayaan ekonomi kerakyatan berbasis teknologi.",
                "Tentang Portal UMKM Desa Kolor",
                "Portal UMKM Desa Kolor merupakan platform etalase digital yang dirancang untuk memperluas jangkauan pemasaran pelaku Usaha Mikro, Kecil, dan Menengah di lingkungan Desa Kolor.",
                "Mendorong kemandirian ekonomi warga desa melalui transformasi digital yang inklusif, transparan, dan berkelanjutan.",
                "🏪", "Etalase Digital 24 Jam", "Produk UMKM warga desa dapat diakses kapan saja dan dari mana saja oleh calon pembeli.",
                "🤝", "Transaksi Langsung", "Pembeli terhubung langsung ke WhatsApp pemilik usaha tanpa potongan biaya perantara.",
                "🚀", "Digitalisasi Desa", "Mendorong pelaku usaha lokal naik kelas melalui pemanfaatan teknologi informasi.",
                "Balai Desa Kolor, Kec. Kota Sumenep, Kabupaten Sumenep, Jawa Timur",
                "6281234567890",
                "umkmdesakolor@gmail.com",
                "@kknt87_desakolor"
            ))
        db.commit()
        cursor.close()

# Jalankan inisialisasi tabel saat aplikasi pertama kali dimuat
try:
    init_db()
except Exception as e:
    print(f"Peringatan init_db: {e}")

# --- RUTE PUBLIK ---
@app.route('/')
def beranda():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM settings WHERE id = 1")
    settings = cursor.fetchone()
    cursor.execute("SELECT * FROM stores ORDER BY id DESC")
    stores = cursor.fetchall()
    cursor.execute("SELECT * FROM activities ORDER BY id DESC")
    activities = cursor.fetchall()
    cursor.close()
    return render_template('beranda.html', settings=settings, stores=stores, activities=activities)

# --- RUTE AUTENTIKASI ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM settings WHERE id = 1")
    settings = cursor.fetchone()
    cursor.close()
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USERNAME and request.form['password'] == ADMIN_PASSWORD:
            session['logged_in'] = True
            flash("Berhasil login! Selamat datang di Panel Admin.", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Username atau password salah!", "error")
    return render_template('login.html', settings=settings)

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('beranda'))

# --- RUTE ADMIN ---
@app.route('/admin')
def admin_dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM settings WHERE id = 1")
    settings = cursor.fetchone()
    cursor.execute("SELECT * FROM stores ORDER BY id DESC")
    stores = cursor.fetchall()
    cursor.execute("SELECT * FROM activities ORDER BY id DESC")
    activities = cursor.fetchall()
    cursor.close()
    return render_template('admin.html', settings=settings, stores=stores, activities=activities)

@app.route('/admin/settings/update', methods=['POST'])
def update_settings():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    title = request.form['title']
    welcome_text = request.form['welcome_text']
    footer_title = request.form['footer_title']
    footer_desc = request.form['footer_desc']

    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT bg_image, body_bg, footer_logo FROM settings WHERE id = 1")
    current = cursor.fetchone()
    bg_image = current['bg_image'] if current else ""
    body_bg = current['body_bg'] if current else ""
    footer_logo = current['footer_logo'] if current else ""

    if 'bg_file' in request.files and request.files['bg_file'].filename != '':
        uploaded_bg = upload_to_cloudinary(request.files['bg_file'], "umkm_desa_kolor/settings")
        if uploaded_bg:
            delete_from_cloudinary(bg_image)
            bg_image = uploaded_bg

    if 'body_file' in request.files and request.files['body_file'].filename != '':
        uploaded_body = upload_to_cloudinary(request.files['body_file'], "umkm_desa_kolor/settings")
        if uploaded_body:
            delete_from_cloudinary(body_bg)
            body_bg = uploaded_body

    if 'logo_file' in request.files and request.files['logo_file'].filename != '':
        uploaded_logo = upload_to_cloudinary(request.files['logo_file'], "umkm_desa_kolor/settings")
        if uploaded_logo:
            delete_from_cloudinary(footer_logo)
            footer_logo = uploaded_logo

    cursor.execute('''
        UPDATE settings SET 
            title = %s, welcome_text = %s, bg_image = %s, body_bg = %s,
            footer_logo = %s, footer_title = %s, footer_desc = %s
        WHERE id = 1
    ''', (title, welcome_text, bg_image, body_bg, footer_logo, footer_title, footer_desc))
    db.commit()
    cursor.close()
    flash("Pengaturan Beranda, Logo & Footer berhasil diperbarui!", "success")
    return redirect(url_for('admin_dashboard'))

# --- RUTE UPDATE TENTANG & KONTAK ---
@app.route('/admin/info/update', methods=['POST'])
def update_info():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    about_title = request.form['about_title']
    about_text = request.form['about_text']
    about_vision = request.form['about_vision']

    feat1_icon = request.form['feat1_icon'].strip() or '🏪'
    feat1_title = request.form['feat1_title']
    feat1_desc = request.form['feat1_desc']

    feat2_icon = request.form['feat2_icon'].strip() or '🤝'
    feat2_title = request.form['feat2_title']
    feat2_desc = request.form['feat2_desc']

    feat3_icon = request.form['feat3_icon'].strip() or '🚀'
    feat3_title = request.form['feat3_title']
    feat3_desc = request.form['feat3_desc']

    contact_address = request.form['contact_address']
    contact_whatsapp = request.form['contact_whatsapp'].strip()
    contact_email = request.form['contact_email'].strip()
    contact_instagram = request.form['contact_instagram'].strip()

    if contact_whatsapp.startswith('0'):
        contact_whatsapp = '62' + contact_whatsapp[1:]

    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        UPDATE settings SET 
            about_title = %s, about_text = %s, about_vision = %s,
            feat1_icon = %s, feat1_title = %s, feat1_desc = %s,
            feat2_icon = %s, feat2_title = %s, feat2_desc = %s,
            feat3_icon = %s, feat3_title = %s, feat3_desc = %s,
            contact_address = %s, contact_whatsapp = %s, contact_email = %s, contact_instagram = %s
        WHERE id = 1
    ''', (
        about_title, about_text, about_vision,
        feat1_icon, feat1_title, feat1_desc,
        feat2_icon, feat2_title, feat2_desc,
        feat3_icon, feat3_title, feat3_desc,
        contact_address, contact_whatsapp, contact_email, contact_instagram
    ))
    db.commit()
    cursor.close()
    flash("Informasi Tentang UMKM, Kartu Keunggulan & Kontak berhasil diperbarui!", "success")
    return redirect(url_for('admin_dashboard'))

# --- RUTE CRUD TOKO UMKM ---
@app.route('/admin/store/add', methods=['POST'])
def add_store():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    name = request.form['name']
    description = request.form['description']
    whatsapp = request.form['whatsapp'].strip()

    if whatsapp.startswith('0'):
        whatsapp = '62' + whatsapp[1:]

    photo_url = ""
    if 'photo' in request.files and request.files['photo'].filename != '':
        uploaded_url = upload_to_cloudinary(request.files['photo'], "umkm_desa_kolor/stores")
        if uploaded_url:
            photo_url = uploaded_url

    if not photo_url:
        photo_url = "https://via.placeholder.com/400x250?text=No+Image"

    db = get_db()
    cursor = db.cursor()
    cursor.execute("INSERT INTO stores (name, description, whatsapp, photo_url) VALUES (%s, %s, %s, %s)",
                   (name, description, whatsapp, photo_url))
    db.commit()
    cursor.close()
    flash("Toko UMKM baru berhasil ditambahkan!", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/store/edit/<int:id>', methods=['POST'])
def edit_store(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    name = request.form['name']
    description = request.form['description']
    whatsapp = request.form['whatsapp'].strip()

    if whatsapp.startswith('0'):
        whatsapp = '62' + whatsapp[1:]

    db = get_db()
    cursor = db.cursor()

    if 'photo' in request.files and request.files['photo'].filename != '':
        uploaded_url = upload_to_cloudinary(request.files['photo'], "umkm_desa_kolor/stores")
        if uploaded_url:
            cursor.execute("SELECT photo_url FROM stores WHERE id = %s", (id,))
            old_store = cursor.fetchone()
            if old_store and old_store['photo_url']:
                delete_from_cloudinary(old_store['photo_url'])

            cursor.execute("UPDATE stores SET name=%s, description=%s, whatsapp=%s, photo_url=%s WHERE id=%s",
                           (name, description, whatsapp, uploaded_url, id))
    else:
        cursor.execute("UPDATE stores SET name=%s, description=%s, whatsapp=%s WHERE id=%s",
                       (name, description, whatsapp, id))

    db.commit()
    cursor.close()
    flash("Data Toko UMKM berhasil diubah!", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/store/delete/<int:id>', methods=['POST'])
def delete_store(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT photo_url FROM stores WHERE id = %s", (id,))
    store = cursor.fetchone()
    if store and store['photo_url']:
        delete_from_cloudinary(store['photo_url'])

    cursor.execute("DELETE FROM stores WHERE id = %s", (id,))
    db.commit()
    cursor.close()
    flash("Toko UMKM berhasil dihapus!", "success")
    return redirect(url_for('admin_dashboard'))

# --- RUTE CRUD KEGIATAN KKNT (PROFIL) ---
@app.route('/admin/activity/add', methods=['POST'])
def add_activity():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    title = request.form['title']
    description = request.form['description']

    photo_url = ""
    if 'photo' in request.files and request.files['photo'].filename != '':
        uploaded_url = upload_to_cloudinary(request.files['photo'], "umkm_desa_kolor/activities")
        if uploaded_url:
            photo_url = uploaded_url

    if not photo_url:
        photo_url = "https://via.placeholder.com/600x400?text=Kegiatan+KKNT"

    db = get_db()
    cursor = db.cursor()
    cursor.execute("INSERT INTO activities (title, description, photo_url) VALUES (%s, %s, %s)",
                   (title, description, photo_url))
    db.commit()
    cursor.close()
    flash("Dokumentasi Kegiatan KKNT berhasil ditambahkan!", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/activity/edit/<int:id>', methods=['POST'])
def edit_activity(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    title = request.form['title']
    description = request.form['description']
    db = get_db()
    cursor = db.cursor()

    if 'photo' in request.files and request.files['photo'].filename != '':
        uploaded_url = upload_to_cloudinary(request.files['photo'], "umkm_desa_kolor/activities")
        if uploaded_url:
            cursor.execute("SELECT photo_url FROM activities WHERE id = %s", (id,))
            old_act = cursor.fetchone()
            if old_act and old_act['photo_url']:
                delete_from_cloudinary(old_act['photo_url'])

            cursor.execute("UPDATE activities SET title=%s, description=%s, photo_url=%s WHERE id=%s",
                           (title, description, uploaded_url, id))
    else:
        cursor.execute("UPDATE activities SET title=%s, description=%s WHERE id=%s",
                       (title, description, id))

    db.commit()
    cursor.close()
    flash("Dokumentasi Kegiatan KKNT berhasil diperbarui!", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/activity/delete/<int:id>', methods=['POST'])
def delete_activity(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT photo_url FROM activities WHERE id = %s", (id,))
    act = cursor.fetchone()
    if act and act['photo_url']:
        delete_from_cloudinary(act['photo_url'])

    cursor.execute("DELETE FROM activities WHERE id = %s", (id,))
    db.commit()
    cursor.close()
    flash("Dokumentasi Kegiatan KKNT berhasil dihapus!", "success")
    return redirect(url_for('admin_dashboard'))
# --- RUTE SEO (SITEMAP & ROBOTS) ---
@app.route('/sitemap.xml')
def sitemap():
    base_url = request.url_root.rstrip('/')
    ns = "http://" + "www.sitemaps.org" + "/schemas/sitemap/0.9"
    xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="{ns}">
  <url>
    <loc>{base_url}/</loc>
    <lastmod>2026-12-25</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""
    return Response(xml_content, mimetype='application/xml')

@app.route('/robots.txt')
def robots():
    base_url = request.url_root.rstrip('/')
    txt_content = f"""User-agent: *
Allow: /
Sitemap: {base_url}/sitemap.xml"""
    return Response(txt_content, mimetype='text/plain')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
