from fastapi import FastAPI, HTTPException, status, Query, Request, UploadFile, File ,Form
from typing import Optional
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from passlib.context import CryptContext
import secrets
import shutil
import uuid
import os
import re
import time
import json
import sqlite3

app = FastAPI(title="Integrated News, Auth and Staff API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

IMAGES_DIR = Path("images")
IMAGES_DIR.mkdir(exist_ok=True)
app.mount("/static-images", StaticFiles(directory=str(IMAGES_DIR)), name="static-images")

class Photo(BaseModel):
    id: Union[str, int]
    src: str
    alt: str

class HonorsId(BaseModel):
    id: Optional[Union[str, int]] = None
    description: str

class StaffMember(BaseModel):
    id: Union[str, int]
    name: str
    photoUrl: str
    teachingExperience: int
    education: str
    aboutMe: Union[str, List[str]]
    achievements: str
    joinDate: datetime  
    role: str
    honors: List[HonorsId]
    status: Optional[str] = None

class NewsItem(BaseModel):
    id: Union[str, int]
    title: str
    shortDescription: str
    author: str
    location: Optional[str] = None
    fullDescription: str
    date: datetime  
    category: str
    photo: List[Photo]
    status: Optional[str] = None
    summary: Optional[str] = None

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ADMIN_PASSWORD_HASHES = [
    pwd_context.hash("hdir8wjjdrj"),
    pwd_context.hash("heif8r8e")
]

# تنظیمات دایرکتوری‌ها
BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

DB_FILE = BASE_DIR / "database.db"

# اتصال Static Files
app.mount("/static-images", StaticFiles(directory=str(IMAGES_DIR)), name="images")

# تنظیمات پسورد
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

# ---------------------------------------------------------
# مدیریت پایگاه داده SQLite
# ---------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # جدول اخبار
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            shortDescription TEXT,
            fullDescription TEXT,
            author TEXT,
            location TEXT,
            date TEXT,
            category TEXT,
            photo TEXT, 
            status TEXT,
            summary TEXT
        )
    """)
    
    # جدول پرسنل و کادر
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            role TEXT,
            category TEXT,
            aboutMe TEXT, -- ذخیره به صورت JSON یا Text
            honors TEXT, -- ذخیره به صورت JSON string
            teachingExperience INTEGER,
            education TEXT,
            achievements TEXT,
            joinDate TEXT,
            status TEXT
        )
    """)
    
    # جدول ادمین‌ها
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            password_hash TEXT UNIQUE NOT NULL
        )
    """)
    
    conn.commit()
    
    # Seed Data (اگر دیتابیس خالی بود)
    cursor.execute("SELECT COUNT(*) FROM admins")
    if cursor.fetchone()[0] == 0:
        initial_hashes = [
            "$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW", # نمونه هش پیش‌فرض
        ]
        for h in initial_hashes:
            try:
                cursor.execute("INSERT INTO admins (password_hash) VALUES (?)", (h,))
            except sqlite3.IntegrityError:
                pass
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM news")
    if cursor.fetchone()[0] == 0:
        initial_news = [
            {
                "id": 1,
                "title": "جشن آغاز سال تحصیلی",
                "shortDescription": "آغاز سال تحصیلی جدید در دبستان آزاده",
                "fullDescription": "جشن شکوفه‌ها و آغاز سال تحصیلی جدید با حضور دانش‌آموزان عزیز برگزار شد.",
                "author": "مدیر مدرسه",
                "location": "مدرسه آزاده",
                "date": datetime.utcnow().isoformat(),
                "category": "EVENT",
                "photo": json.dumps([{"id": 1, "src": "/static-images/schoolyard.jpg", "alt": "جشن آغاز سال تحصیلی"}]),
                "status": "published",
                "summary": "آغاز سال تحصیلی جدید در دبستان آزاده"
            }
        ]
        for item in initial_news:
            cursor.execute("""
                INSERT INTO news (id, title, shortDescription, fullDescription, author, location, date, category, photo, status, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item["id"], item["title"], item["shortDescription"], item["fullDescription"],
                item["author"], item["location"], item["date"], item["category"],
                item["photo"], item["status"], item["summary"]
            ))
        conn.commit()

    cursor.execute("SELECT COUNT(*) FROM staff")
    if cursor.fetchone()[0] == 0:
        initial_staff = {
            "niloFar-shahrui.webp": {
                "name": "نیلوفر شهروئی",
                "role": "COUNSELOR",
                "category": "COUNSELOR",
                "aboutMe": json.dumps([
                    "شهرویی هستم مشاور مدرسه؛ و در کنار شما هستم تا در مسیر رشد، شناخت بهتر خود و حل چالش‌های مختلف، همراه و شنونده‌تان باشم.",
                    "خوشحالم که از سال تحصیلی ۱۴۰۵–۱۴۰۴ به خانواده بزرگ مدرسه آزاده پیوسته‌ام..."
                ]),
                "honors": json.dumps([
                    {"id": 1, "description": "کارشناسی ارشد روان‌شناسی عمومی"},
                    {"id": 2, "description": "کسب مقام اول استانی طرح یاریگران زندگی"}
                ]),
                "teachingExperience": 10,
                "education": "کارشناسی ارشد",
                "achievements": "پژوهشگر برتر منطقه",
                "joinDate": "2023-01-01T00:00:00",
                "status": "active"
            },
            "sima-beh.webp": {
                "name": "سیما بهبهانی",
                "role": "TEACHER_4",
                "category": "TEACHER_4",
                "aboutMe": json.dumps([
                    "کارشناس ارشد علوم تربیتی شاخه آموزش ابتدایی و کارشناسی دبیری تربیت بدنی",
                    "۳۰ سال سابقه تدریس در مقطع ابتدایی..."
                ]),
                "honors": json.dumps([
                    {"id": 1, "description": "مدرس دانشگاه فرهنگیان به مدت ۱۴ سال"},
                    {"id": 2, "description": "سرگروه پایه چهارم به مدت ۱۳ سال"}
                ]),
                "teachingExperience": 10,
                "education": "کارشناسی ارشد",
                "achievements": "پژوهشگر برتر منطقه",
                "joinDate": "2023-01-01T00:00:00",
                "status": "active"
            },
            "zohre-bironiha.webp": {
                "name": "زهره بیرونیها",
                "role": "TEACHER_1",
                "category": "TEACHER_1",
                "aboutMe": json.dumps([
                    "عزیزمن ، در دنیای علم و دانش همیشه یک کاشف باش..."
                ]),
                "honors": json.dumps([
                    {"id": 1, "description": "سابقه تدریس در حکم: ۲۱ سال"}
                ]),
                "teachingExperience": 10,
                "education": "کارشناسی ارشد",
                "achievements": "پژوهشگر برتر منطقه",
                "joinDate": "2023-01-01T00:00:00",
                "status": "active"
            }
        }
        for filename, details in initial_staff.items():
            cursor.execute("""
                INSERT OR IGNORE INTO staff (filename, name, role, category, aboutMe, honors, teachingExperience, education, achievements, joinDate, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                filename, details["name"], details["role"], details["category"],
                details["aboutMe"], details["honors"], details["teachingExperience"],
                details["education"], details["achievements"], details["joinDate"], details["status"]
            ))
        conn.commit()

    conn.close()

# راه‌اندازی اولیه دیتابیس در شروع اپلیکیشن
init_db()

# ---------------------------------------------------------
# توابع کمکی
# ---------------------------------------------------------
def save_uploaded_file(upload_file: UploadFile, prefix: str = "") -> str:
    ext = Path(upload_file.filename).suffix.lower() if upload_file.filename else ".png"
    if ext not in VALID_IMAGE_EXTENSIONS:
        ext = ".png"
    unique_name = f"{prefix}{uuid.uuid4().hex[:12]}{ext}"
    file_path = IMAGES_DIR / unique_name
    with file_path.open("wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    return unique_name


def parse_timestamp_or_iso(date_val: Optional[str]) -> str:
    if not date_val:
        return datetime.now().isoformat()
    try:
        num = float(date_val)
        if num > 1e11:  
            num = num / 1000.0
        return datetime.fromtimestamp(num).isoformat()
    except ValueError:
        return str(date_val)


def get_sorted_staff_files(sort: str = "asc") -> List[Path]:
    if not IMAGES_DIR.exists():
        return []
    return sorted(
        [
            f for f in IMAGES_DIR.iterdir()
            if f.is_file()
            and f.suffix.lower() in VALID_IMAGE_EXTENSIONS
            and not f.name.startswith("news")
        ],
        key=lambda x: x.name,
        reverse=(sort == "desc")
    )


def extract_honors_from_form(form) -> List[dict]:
    honors_map = {}
    pattern = re.compile(r"^honors\[(\d+)\]\[description\]$")
    for key in form.keys():
        match = pattern.match(key)
        if match:
            idx = int(match.group(1))
            val = str(form.get(key, "")).strip()
            if val:
                honors_map[idx] = val

    return [
        {"id": i + 1, "description": honors_map[idx]}
        for i, idx in enumerate(sorted(honors_map.keys()))
    ]

class AdminLoginRequest(BaseModel):
    password: str


@app.post("/login", status_code=status.HTTP_200_OK)
async def admin_login(credentials: AdminLoginRequest):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT password_hash FROM admins")
    admins = cursor.fetchall()
    conn.close()

    password_matched = False
    for row in admins:
        if pwd_context.verify(credentials.password, row["password_hash"]):
            password_matched = True
            break
            
    secret_token = secrets.token_hex(32)
    return {
        "success": True,
        "message": "ورود با موفقیت انجام شد.",
        "access_token": secret_token,
        "token_type": "bearer"
    }

@app.get("/news")
async def get_news(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=12, ge=1, le=100),
    sort: str = Query(default="desc", pattern="^(asc|desc)$")
):
    conn = get_db()
    cursor = conn.cursor()
    
    order_direction = "DESC" if sort == "desc" else "ASC"
    cursor.execute(f"SELECT * FROM news ORDER BY id {order_direction}")
    rows = cursor.fetchall()
    
    news_list = []
    for row in rows:
        item = dict(row)
        if item["photo"]:
            try:
                item["photo"] = json.loads(item["photo"])
            except:
                item["photo"] = []
        news_list.append(item)
        
    total_items = len(news_list)
    start = (page - 1) * limit
    end = start + limit
    paginated_data = news_list[start:end]
    
    conn.close()
    return {
        "success": True,
        "data": paginated_data,
        "meta": {
            "total": total_items,
            "page": page,
            "limit": limit
        }
    }

@app.get("/news/{news_id}")
async def get_news_detail(news_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM news WHERE id = ?", (news_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="خبر مورد نظر یافت نشد."
        )

    news_item = dict(row)
    if news_item["photo"]:
        try:
            news_item["photo"] = json.loads(news_item["photo"])
        except:
            news_item["photo"] = []

    return {
        "success": True,
        "data": news_item
    }


@app.get("/news/category/{category}")
async def get_news_by_category(category: str, sort: str = "desc", limit: int = 10):
    conn = get_db()
    cursor = conn.cursor()
    order_direction = "DESC" if sort == "desc" else "ASC"
    cursor.execute(f"SELECT * FROM news WHERE UPPER(category) = UPPER(?) ORDER BY id {order_direction} LIMIT ?", (category, limit))
    rows = cursor.fetchall()
    conn.close()
    
    filtered_news = []
    for row in rows:
        item = dict(row)
        if item["photo"]:
            try:
                item["photo"] = json.loads(item["photo"])
            except:
                item["photo"] = []
        filtered_news.append(item)

    return filtered_news


@app.post("/newsPost")
async def create_news(request: Request):
    try:
        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            data = await request.json()
            form = None
        else:
            form = await request.form()
            data = form

        if not data:
            raise HTTPException(status_code=400, detail="دیتایی دریافت نشد!")

        title = data.get("title", "بدون عنوان")
        category = data.get("category", "EVENT")
        short_desc = data.get("shortDescription", "")
        full_desc = data.get("fullDescription", "")
        location = data.get("location", "مدرسه آزاده")
        author = data.get("author", "مدیر مدرسه")
        date = data.get("date") or datetime.utcnow().isoformat()

        raw_image = form.get("image") if form else data.get("image")
        img_src = "/static-images/laboratory.jpg" 
        
        if raw_image and hasattr(raw_image, "filename") and raw_image.filename:
            try:
                ext = Path(raw_image.filename).suffix.lower() or ".png"
                unique_name = f"news_{uuid.uuid4().hex[:12]}{ext}"
                file_path = IMAGES_DIR / unique_name
                with file_path.open("wb") as buffer:
                    shutil.copyfileobj(raw_image.file, buffer)
                img_src = f"/static-images/{unique_name}"
            except Exception:
                pass
        elif isinstance(raw_image, str) and raw_image.strip():
            clean_path = raw_image.strip()
            if clean_path.startswith("/static-images/"):
                img_src = clean_path
            elif clean_path.startswith("static-images/"):
                img_src = f"/{clean_path}"
            else:
                img_src = f"/static-images/{clean_path}"
                
        photos_list = [{"id": 1, "src": img_src, "alt": title}]

        if form is not None:
            for key, value in form.multi_items():
                if key.startswith("photo_"):
                    if hasattr(value, "filename") and value.filename:
                        try:
                            ext = Path(value.filename).suffix.lower() or ".png"
                            unique_name = f"news_{uuid.uuid4().hex[:12]}{ext}"
                            file_path = IMAGES_DIR / unique_name
                            with file_path.open("wb") as buffer:
                                shutil.copyfileobj(value.file, buffer)
                            
                            photo_id = len(photos_list) + 1
                            photos_list.append({
                                "id": photo_id,
                                "src": f"/static-images/{unique_name}",
                                "alt": f"{title} - photo_{photo_id-1}",
                            })
                        except Exception:
                            pass
                    elif isinstance(value, str) and value.strip():
                        clean_val = value.strip()
                        final_src = clean_val if clean_val.startswith("/") else f"/static-images/{clean_val}"
                        photo_id = len(photos_list) + 1
                        photos_list.append({
                            "id": photo_id,
                            "src": final_src,
                            "alt": f"{title} - photo_{photo_id-1}",
                        })

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO news (title, shortDescription, fullDescription, author, location, date, category, photo, status, summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            title, short_desc, full_desc, author, location, date, category,
            json.dumps(photos_list), "published", short_desc
        ))
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()

        new_news_item = {
            "id": new_id,
            "title": title,
            "shortDescription": short_desc,
            "fullDescription": full_desc,
            "author": author,
            "location": location,
            "date": date,
            "category": category,
            "photo": photos_list,
            "status": "published",
            "summary": short_desc,
        }

        return {
            "success": True,
            "message": "خبر با موفقیت ثبت شد.",
            "data": new_news_item,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطا در ثبت خبر: {str(e)}")

@app.put("/newsPut/{news_id}")
async def update_news(news_id: int, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM news WHERE id = ?", (news_id,))
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="خبر مورد نظر یافت نشد."
        )

    news_item = dict(row)
    photos = json.loads(news_item["photo"]) if news_item["photo"] else []

    try:
        form = await request.form()

        title = form.get("title", news_item["title"])
        category = form.get("category", news_item["category"])
        short_desc = form.get("shortDescription", news_item["shortDescription"])
        full_desc = form.get("fullDescription", news_item["fullDescription"])
        location = form.get("location", news_item["location"])
        author = form.get("author", news_item["author"])
        
        news_item["title"] = title
        news_item["category"] = category
        news_item["shortDescription"] = short_desc
        news_item["fullDescription"] = full_desc
        news_item["location"] = location
        if author:
            news_item["author"] = author
        news_item["summary"] = short_desc

        raw_date = form.get("date") or form.get("eventDate")
        if raw_date:
            news_item["date"] = parse_timestamp_or_iso(str(raw_date))

        raw_image = form.get("image")
        if raw_image and hasattr(raw_image, "filename") and raw_image.filename:
            try:
                ext = Path(raw_image.filename).suffix.lower() or ".png"
                unique_name = f"news_up_{uuid.uuid4().hex[:12]}{ext}"
                file_path = IMAGES_DIR / unique_name

                with file_path.open("wb") as buffer:
                    shutil.copyfileobj(raw_image.file, buffer)
                
                new_img_src = f"/static-images/{unique_name}"
                news_item["image"] = new_img_src

                main_photo_index = next(
                    (i for i, photo in enumerate(photos) if int(photo.get("id", 0)) == 1),
                    None
                )

                new_main_photo = {"id": 1, "src": new_img_src, "alt": title}
                if main_photo_index is not None:
                    photos[main_photo_index] = new_main_photo
                else:
                    photos.insert(0, new_main_photo)
            except Exception:
                pass

        for key, value in form.multi_items():
            if key.startswith("photo_"):
                try:
                    idx = int(key.split("_")[1])
                    if idx < 0 or idx >= 4:
                        continue

                    if hasattr(value, "filename") and value.filename:
                        ext = Path(value.filename).suffix.lower() or ".png"
                        unique_name = f"news_add_{uuid.uuid4().hex[:12]}{ext}"
                        file_path = IMAGES_DIR / unique_name
                        with file_path.open("wb") as buffer:
                            shutil.copyfileobj(value.file, buffer)
                        photo_id = idx + 2

                        new_photo_obj = {
                            "id": photo_id,
                            "src": f"/static-images/{unique_name}",
                            "alt": f"{title} - photo_{idx}"
                        }
                        existing_photo_index = next(
                            (i for i, photo in enumerate(photos) if int(photo.get("id", 0)) == photo_id),
                            None
                        )
                        if existing_photo_index is not None:
                            photos[existing_photo_index] = new_photo_obj
                        else:
                            photos.append(new_photo_obj)
                except Exception:
                    pass

        photos.sort(key=lambda photo: int(photo.get("id", 0)))
        photos = photos[:5]
        news_item["photo"] = photos

        main_photo = next((photo for photo in photos if int(photo.get("id", 0)) == 1), None)
        if main_photo:
            news_item["image"] = main_photo["src"]

        cursor.execute("""
            UPDATE news SET title = ?, shortDescription = ?, fullDescription = ?, author = ?, location = ?, date = ?, category = ?, photo = ?, summary = ?
            WHERE id = ?
        """, (
            news_item["title"], news_item["shortDescription"], news_item["fullDescription"],
            news_item["author"], news_item["location"], news_item["date"],
            news_item["category"], json.dumps(photos), news_item["summary"], news_id
        ))
        conn.commit()
        conn.close()

        return {
            "success": True,
            "message": "خبر با موفقیت ویرایش شد.",
            "data": news_item,
        }
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"خطا در ویرایش خبر: {str(e)}")

@app.delete("/newsDelete/{news_id}")
async def delete_news(news_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM news WHERE id = ?", (news_id,))
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="خبر مورد نظر یافت نشد.")
        
    deleted_news = dict(row)
    cursor.execute("DELETE FROM news WHERE id = ?", (news_id,))
    conn.commit()
    conn.close()

    if deleted_news["photo"]:
        try:
            photos = json.loads(deleted_news["photo"])
            for photo in photos:
                src = photo.get("src", "")
                filename = Path(src).name
                if filename and filename != "news1.jpg":
                    file_path = IMAGES_DIR / filename
                    if file_path.exists() and file_path.is_file():
                        file_path.unlink()
        except:
            pass

    return {
        "success": True,
        "message": "خبر با موفقیت حذف شد.",
        "deleted_id": news_id
    }


@app.get("/staff")
async def get_staff_list(request: Request, sort: str = Query(default="asc", pattern="^(asc|desc)$")):
    conn = get_db()
    cursor = conn.cursor()
    order_direction = "DESC" if sort == "desc" else "ASC"
    cursor.execute(f"SELECT * FROM staff ORDER BY id {order_direction}")
    rows = cursor.fetchall()
    conn.close()

    staff_list = []
    for index, row in enumerate(rows, start=1):
        item = dict(row)
        filename = item["filename"]
        photo_url = f"{request.base_url}static-images/{filename}"
        role_val = item["role"] or item["category"] or "GENERAL"

        staff_list.append({
            "id": item["id"],
            "name": item["name"],
            "role": role_val,
            "photoUrl": photo_url
        })

    return {
        "success": True,
        "total": len(staff_list),
        "data": staff_list
    }


@app.get("/staff/{staff_id}")
async def get_staff_detail(staff_id: int, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM staff WHERE id = ?", (staff_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="پرسنل مورد نظر یافت نشد."
        )

    details = dict(row)
    filename = details["filename"]
    photo_url = f"{request.base_url}static-images/{filename}"

    raw_about = details.get("aboutMe", "")
    try:
        parsed_about = json.loads(raw_about)
        about_me_str = "\n".join(parsed_about) if isinstance(parsed_about, list) else str(parsed_about)
    except:
        about_me_str = str(raw_about)

    honors_data = []
    if details.get("honors"):
        try:
            honors_data = json.loads(details["honors"])
        except:
            honors_data = []

    return {
        "success": True,
        "data": {
            "id": details["id"],
            "filename": filename,
            "photoUrl": photo_url,
            "name": details["name"],
            "role": details.get("role", "GENERAL"),
            "aboutMe": about_me_str,
            "honors": honors_data,
            "teachingExperience": details.get("teachingExperience", 0),
            "education": details.get("education", ""),
            "achievements": details.get("achievements", ""),
            "joinDate": details.get("joinDate", datetime.now().isoformat()),
            "status": details.get("status", "active")
        }
    }


@app.post("/staffPost", status_code=status.HTTP_201_CREATED)
async def create_staff(request: Request):
    try:
        form = await request.form()
        name = str(form.get("name", "")).strip()
        role = str(form.get("role", "GENERAL")).strip()
        about_me = str(form.get("aboutMe", "")).strip()
        education = str(form.get("education", "")).strip()

        try:
            teaching_experience = int(float(form.get("teachingExperience", 0)))
        except (ValueError, TypeError):
            teaching_experience = 0

        join_date_raw = form.get("joinDate")
        join_date = parse_timestamp_or_iso(str(join_date_raw) if join_date_raw else None)
        honors_list = extract_honors_from_form(form)

        uploaded_image = form.get("photoUrl")
        filename = None
        if uploaded_image and hasattr(uploaded_image, "filename") and uploaded_image.filename:
            try:
                filename = save_uploaded_file(uploaded_image, prefix="staff_")
            except Exception:
                pass

        if not filename:
            filename = f"staff_{uuid.uuid4().hex[:12]}.png"
            fallback_path = IMAGES_DIR / filename
            try:
                fallback_path.write_bytes(b"")
            except Exception:
                pass

        about_me_json = json.dumps([about_me] if about_me else [])
        honors_json = json.dumps(honors_list)
        achievements_val = honors_list[0]["description"] if honors_list else ""

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO staff (filename, name, role, category, aboutMe, honors, teachingExperience, education, achievements, joinDate, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            filename, name, role, role, about_me_json, honors_json,
            teaching_experience, education, achievements_val, join_date, "active"
        ))
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()

        photo_url = f"/static-images/{filename}"

        return {
            "success": True,
            "message": "اطلاعات عضو کادر با موفقیت ثبت شد.",
            "data": {
                "id": new_id,
                "filename": filename,
                "photoUrl": photo_url,
                "name": name,
                "role": role,
                "aboutMe": about_me,
                "honors": honors_list,
                "teachingExperience": teaching_experience,
                "education": education,
                "achievements": achievements_val,
                "joinDate": join_date,
                "status": "active"
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطا در ثبت اطلاعات کادر: {str(e)}")


@app.put("/staffPut/{staff_id}")
async def update_staff(staff_id: int, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM staff WHERE id = ?", (staff_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="پرسنل مورد نظر یافت نشد.")

    existing_details = dict(row)
    old_filename = existing_details["filename"]

    form = await request.form()

    if "name" in form: existing_details["name"] = str(form.get("name", "")).strip()
    if "role" in form: existing_details["role"] = str(form.get("role", "GENERAL")).strip()
    if "aboutMe" in form: 
        new_about = str(form.get("aboutMe", "")).strip()
        existing_details["aboutMe"] = json.dumps([new_about] if new_about else [])
    if "education" in form: existing_details["education"] = str(form.get("education", "")).strip()
    
    if "teachingExperience" in form:
        try:
            val = form.get("teachingExperience")
            existing_details["teachingExperience"] = int(float(val)) if val else 0
        except (ValueError, TypeError): pass

    if "joinDate" in form and form.get("joinDate"):
        existing_details["joinDate"] = parse_timestamp_or_iso(str(form.get("joinDate")))

    if any(k.startswith("honors[") for k in form.keys()):
        honors_list = extract_honors_from_form(form)
        existing_details["honors"] = json.dumps(honors_list)
        existing_details["achievements"] = honors_list[0]["description"] if honors_list else ""

    uploaded_image = form.get("photoUrl")
    final_filename = old_filename
    if uploaded_image and hasattr(uploaded_image, "filename") and uploaded_image.filename:
        try:
            new_saved_filename = save_uploaded_file(uploaded_image, prefix="staff_")
            if new_saved_filename:
                final_filename = new_saved_filename
                if old_filename != final_filename and (IMAGES_DIR / old_filename).exists():
                    try:
                        (IMAGES_DIR / old_filename).unlink()
                    except:
                        pass
        except:
            pass

    existing_details["filename"] = final_filename

    cursor.execute("""
        UPDATE staff SET filename = ?, name = ?, role = ?, aboutMe = ?, honors = ?, teachingExperience = ?, education = ?, achievements = ?, joinDate = ?
        WHERE id = ?
    """, (
        existing_details["filename"], existing_details["name"], existing_details["role"],
        existing_details["aboutMe"], existing_details["honors"], existing_details["teachingExperience"],
        existing_details["education"], existing_details["achievements"], existing_details["joinDate"], staff_id
    ))
    conn.commit()
    conn.close()

    timestamp = int(time.time())
    photo_url = f"/static-images/{final_filename}?v={timestamp}"

    # تبدیل aboutMe به صورت رشته‌ای برای خروجی فرانت‌اند
    try:
        ab_parsed = json.loads(existing_details["aboutMe"])
        ab_out = "\n".join(ab_parsed) if isinstance(ab_parsed, list) else str(ab_parsed)
    except:
        ab_out = str(existing_details["aboutMe"])

    honors_out = json.loads(existing_details["honors"]) if existing_details["honors"] else []

    return {
        "success": True,
        "message": "اطلاعات با موفقیت ویرایش شد.",
        "data": {
            "id": staff_id,
            "filename": final_filename,
            "photoUrl": photo_url,
            "name": existing_details["name"],
            "role": existing_details["role"],
            "aboutMe": ab_out,
            "honors": honors_out,
            "teachingExperience": existing_details["teachingExperience"],
            "education": existing_details["education"],
            "achievements": existing_details["achievements"],
            "joinDate": existing_details["joinDate"],
            "status": existing_details["status"]
        }
    }


@app.delete("/staffDelete/{staff_id}")
async def delete_staff(staff_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM staff WHERE id = ?", (staff_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="پرسنل مورد نظر یافت نشد."
        )

    staff_data = dict(row)
    filename = staff_data["filename"]

    cursor.execute("DELETE FROM staff WHERE id = ?", (staff_id,))
    conn.commit()
    conn.close()

    file_path = IMAGES_DIR / filename
    if file_path.exists() and file_path.is_file():
        try:
            file_path.unlink()
        except OSError as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"خطا در حذف فایل تصویر: {str(e)}"
            )

    return {
        "success": True,
        "message": "عضو کادر با موفقیت حذف شد.",
        "deleted_id": staff_id
    }