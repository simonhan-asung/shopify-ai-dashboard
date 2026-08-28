#!/usr/bin/env python3
"""
Shopify 제품 관리 대시보드 (BigQuery SKU Lookup & Gemini 3.6 Flash Engine)
- 엑셀 드롭 시 'code' (SKU) 목록 추출
- 추출된 SKU로 BigQuery DB에서 전체 제품 데이터 조회 및 화면 매핑
- 태그 / 설명 / SEO는 Google Gemini API로 생성
- 저장 히스토리(연/월/일)는 Google Drive의 JSON 파일에 누적 저장
  (BigQuery는 결제 미활성 프로젝트에서 streaming insert / DML INSERT가 막혀 있음)
"""
import os
import io
import json
import time
import threading
from datetime import datetime, timezone
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv
from google.cloud import bigquery
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials as OAuthCredentials
from google.auth.transport.requests import Request as OAuthRequest
from google_auth_oauthlib.flow import InstalledAppFlow
from google import genai
from googleapiclient.discovery import build as gdrive_build
from googleapiclient.http import MediaIoBaseUpload, MediaIoBaseDownload
import requests
load_dotenv()
app = Flask(__name__, static_folder="static", static_url_path="")
# ── 설정값 ────────────────────────────────────────────────
BQ_PROJECT_ID = os.getenv("BQ_PROJECT_ID")
BQ_DATASET_ID = os.getenv("BQ_DATASET_ID")
BQ_TABLE_ID = os.getenv("BQ_TABLE_ID", "shopify_products")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

# Google Drive 저장 히스토리 설정
# (BigQuery는 결제 미활성 프로젝트에서 스트리밍/DML INSERT가 막혀 있어 Drive에 JSON으로 저장)
# 조직 정책(iam.disableServiceAccountKeyCreation)으로 서비스 계정 키 발급이 막혀 있으므로
# 서비스 계정 대신 OAuth 사용자 인증(데스크톱 앱)을 사용한다.
DRIVE_LOG_FILENAME = os.getenv("DRIVE_LOG_FILENAME", "product_edit_log.json")
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID")  # 특정 폴더에 저장하고 싶으면 설정 (본인 계정 소유 폴더면 OK)
# .env에 파일 경로 대신 JSON 내용을 통째로 붙여넣는 방식 (한 줄 문자열)도 지원
GOOGLE_OAUTH_CLIENT_SECRET_JSON = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET_JSON")
GOOGLE_OAUTH_CLIENT_SECRET_FILE = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET_FILE", "oauth_client_secret.json")
GOOGLE_OAUTH_TOKEN_FILE = os.getenv("GOOGLE_OAUTH_TOKEN_FILE", "drive_token.json")

# [수정된 부분 1] 권한(Scope)에 BigQuery 추가
DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/bigquery"
]

# Gemini 설정 (3.6 Flash 모델로 고정)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SHOPIFY_STORE_URL = os.getenv("SHOPIFY_STORE_URL")
SHOPIFY_ACCESS_TOKEN = os.getenv("SHOPIFY_ACCESS_TOKEN")

# [수정된 부분 2] 서비스 계정 대신 통합 OAuth 토큰을 읽도록 수정
def get_bq_client():
    if os.path.exists(GOOGLE_OAUTH_TOKEN_FILE):
        creds = OAuthCredentials.from_authorized_user_file(GOOGLE_OAUTH_TOKEN_FILE, DRIVE_SCOPES)
        return bigquery.Client(project=BQ_PROJECT_ID, credentials=creds)
    return bigquery.Client(project=BQ_PROJECT_ID)

def get_gemini_client():
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY가 .env 파일에 설정되어 있지 않습니다.")
    return genai.Client(api_key=GEMINI_API_KEY)
_oauth_lock = threading.Lock()


def get_drive_service():
    """Google Drive API 클라이언트 생성 (OAuth 사용자 인증 — 서비스 계정 키 불필요)

    최초 1회는 브라우저 창이 열려 구글 로그인/동의가 필요하고,
    이후에는 drive_token.json에 저장된 토큰으로 자동 갱신된다.
    """
    with _oauth_lock:
        creds = None
        if os.path.exists(GOOGLE_OAUTH_TOKEN_FILE):
            creds = OAuthCredentials.from_authorized_user_file(GOOGLE_OAUTH_TOKEN_FILE, DRIVE_SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(OAuthRequest())
            else:
                if GOOGLE_OAUTH_CLIENT_SECRET_JSON:
                    # .env에 JSON을 통째로 넣은 경우 (권장 방식)
                    client_config = json.loads(GOOGLE_OAUTH_CLIENT_SECRET_JSON)
                    flow = InstalledAppFlow.from_client_config(client_config, DRIVE_SCOPES)
                elif os.path.exists(GOOGLE_OAUTH_CLIENT_SECRET_FILE):
                    flow = InstalledAppFlow.from_client_secrets_file(GOOGLE_OAUTH_CLIENT_SECRET_FILE, DRIVE_SCOPES)
                else:
                    raise RuntimeError(
                        "OAuth 클라이언트 설정을 찾을 수 없습니다. "
                        "Google Cloud Console → API 및 서비스 → 사용자 인증 정보에서 "
                        "'데스크톱 앱' 유형의 OAuth 클라이언트 ID를 만들고, 다운로드한 JSON 내용을 "
                        ".env의 GOOGLE_OAUTH_CLIENT_SECRET_JSON 값으로 통째로 붙여넣으세요."
                    )
                creds = flow.run_local_server(port=0)
            with open(GOOGLE_OAUTH_TOKEN_FILE, "w") as token_file:
                token_file.write(creds.to_json())

        return gdrive_build("drive", "v3", credentials=creds, cache_discovery=False)


_drive_log_lock = threading.Lock()


def _find_log_file_id(service):
    query = f"name = '{DRIVE_LOG_FILENAME}' and trashed = false"
    if DRIVE_FOLDER_ID:
        query += f" and '{DRIVE_FOLDER_ID}' in parents"
    results = service.files().list(
        q=query,
        spaces="drive",
        fields="files(id, name)",
        pageSize=1,
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()
    files = results.get("files", [])
    return files[0]["id"] if files else None


def _create_log_file(service):
    metadata = {"name": DRIVE_LOG_FILENAME, "mimeType": "application/json"}
    if DRIVE_FOLDER_ID:
        metadata["parents"] = [DRIVE_FOLDER_ID]
    media = MediaIoBaseUpload(io.BytesIO(b"[]"), mimetype="application/json")
    try:
        file = service.files().create(
            body=metadata, media_body=media, fields="id", supportsAllDrives=True
        ).execute()
    except Exception as e:
        if DRIVE_FOLDER_ID and "File not found" in str(e):
            raise RuntimeError(
                f"DRIVE_FOLDER_ID('{DRIVE_FOLDER_ID}')를 찾을 수 없습니다. "
                "1) 폴더 ID가 정확한지, 2) OAuth로 로그인한 구글 계정이 이 폴더에 "
                "접근 권한이 있는지 확인해주세요."
            ) from e
        raise
    return file["id"]


def _get_or_create_log_file_id(service):
    file_id = _find_log_file_id(service)
    return file_id if file_id else _create_log_file(service)


def _read_log_entries(service, file_id):
    request_dl = service.files().get_media(fileId=file_id, supportsAllDrives=True)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request_dl)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buf.seek(0)
    try:
        raw = buf.read().decode("utf-8") or "[]"
        data = json.loads(raw)
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def _write_log_entries(service, file_id, entries):
    content = json.dumps(entries, ensure_ascii=False, indent=2).encode("utf-8")
    media = MediaIoBaseUpload(io.BytesIO(content), mimetype="application/json")
    service.files().update(fileId=file_id, media_body=media, supportsAllDrives=True).execute()


def append_log_entry(handle, fields):
    """제품 저장 시 Google Drive의 JSON 로그 파일에 스냅샷 한 줄을 추가"""
    with _drive_log_lock:
        service = get_drive_service()
        file_id = _get_or_create_log_file_id(service)
        entries = _read_log_entries(service, file_id)
        entry = {
            "handle": handle,
            "changed_at": datetime.now(timezone.utc).isoformat(),
            "data": fields,
        }
        entries.append(entry)
        _write_log_entries(service, file_id, entries)
        return entry


def read_all_log_entries():
    service = get_drive_service()
    file_id = _get_or_create_log_file_id(service)
    return _read_log_entries(service, file_id)


def get_shopify_product_images(handle):
    """BigQuery에는 실제 Shopify 이미지 ID가 없으므로, 제품 handle로 Shopify에
    직접 조회해서 실제 이미지 id/url/altText를 가져온다.
    (기존 코드는 hash()로 만든 가짜 ID로 product(id: ...)를 조회해서 항상 실패했음)
    """
    if not SHOPIFY_STORE_URL or not SHOPIFY_ACCESS_TOKEN:
        return {}
    try:
        query = """
        query getProductImages($handle: String!) {
          productByHandle(handle: $handle) {
            id
            images(first: 100) {
              edges {
                node {
                  id
                  url
                  altText
                }
              }
            }
          }
        }
        """
        headers = {
            "X-Shopify-Access-Token": SHOPIFY_ACCESS_TOKEN,
            "Content-Type": "application/json"
        }
        url = f"{SHOPIFY_STORE_URL}/admin/api/2024-01/graphql.json"
        response = requests.post(
            url,
            json={"query": query, "variables": {"handle": handle}},
            headers=headers,
            timeout=10,
        )
        data = response.json()
        product = (data.get("data") or {}).get("productByHandle")
        if not product:
            return {}
        images = []
        for edge in product["images"]["edges"]:
            node = edge["node"]
            images.append({
                "id": node["id"],
                "url": node["url"],
                "alt_text": node.get("altText") or "",
            })
        return {"product_id": product["id"], "images": images}
    except Exception as e:
        print(f"Shopify API 오류: {str(e)}")
        return {}
# ── 전체 제품 목록 API (BigQuery) ───────────────────────────
@app.route("/api/products")
def api_products():
    if not BQ_PROJECT_ID or not BQ_DATASET_ID:
        return jsonify({"error": "BQ_PROJECT_ID / BQ_DATASET_ID가 .env에 설정되어 있지 않습니다."}), 500
    client = get_bq_client()
    query = f"""
        SELECT
            handle,
            ANY_VALUE(title) AS title,
            ANY_VALUE(collections) AS collections,
            ANY_VALUE(product_main_image) AS image1,
            ANY_VALUE(product_gallery_2) AS image2,
            ANY_VALUE(product_gallery_3) AS image3,
            ANY_VALUE(description) AS description,
            ANY_VALUE(tags) AS tags,
            ANY_VALUE(seo_title) AS seo_title,
            ANY_VALUE(seo_description) AS seo_description,
            ARRAY_AGG(STRUCT(
                sku, price, compare_at_price, barcode, variant_image_url
            )) AS variants
        FROM `{BQ_PROJECT_ID}.{BQ_DATASET_ID}.{BQ_TABLE_ID}`
        GROUP BY handle
        ORDER BY title
    """
    try:
        rows = client.query(query).result()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    products = []
    for row in rows:
        variants = [
            {
                "sku": v.get("sku"),
                "price": v.get("price"),
                "compare_at_price": v.get("compare_at_price"),
                "barcode": v.get("barcode"),
                "variant_image_url": v.get("variant_image_url"),
            }
            for v in row.variants
        ]
        products.append({
            "handle": row.handle,
            "title": row.title,
            "collections": row.collections,
            "image1": row.image1,
            "image2": row.image2,
            "image3": row.image3,
            "description": row.description,
            "tags": row.tags,
            "seo_title": row.seo_title,
            "seo_description": row.seo_description,
            "variants": variants,
        })
    return jsonify({"products": products, "count": len(products)})
# ── 엑셀 SKU 읽기 ➔ BigQuery 조회 API ──────────────────────
@app.route("/api/upload_excel", methods=["POST"])
def api_upload_excel():
    if 'file' not in request.files:
        return jsonify({"error": "파일이 없습니다."}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "선택된 파일이 없습니다."}), 400
    try:
        df = pd.read_excel(file).fillna("")
        sku_list = []
        sku_order = {}
        for col in df.columns:
            col_clean = str(col).lower().strip()
            if col_clean in ["code", "sku", "item_code", "product_code"]:
                for idx, val in enumerate(df[col]):
                    sku = str(val).strip()
                    if sku and sku not in sku_order:
                        sku_list.append(sku)
                        sku_order[sku] = idx
                break
        if not sku_list:
            for idx, val in enumerate(df.values.flatten()):
                sku = str(val).strip()
                if sku and sku not in sku_order:
                    sku_list.append(sku)
                    sku_order[sku] = idx
        if not sku_list:
            return jsonify({"error": "엑셀에서 SKU(code) 목록을 찾을 수 정을 찾을 수 없습니다."}), 400
        client = get_bq_client()
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter("skus", "STRING", sku_list)
            ]
        )
        query = f"""
            SELECT
                handle,
                ANY_VALUE(title) AS title,
                ANY_VALUE(collections) AS collections,
                ANY_VALUE(product_main_image) AS image1,
                ANY_VALUE(product_gallery_2) AS image2,
                ANY_VALUE(product_gallery_3) AS image3,
                ANY_VALUE(description) AS description,
                ANY_VALUE(tags) AS tags,
                ANY_VALUE(seo_title) AS seo_title,
                ANY_VALUE(seo_description) AS seo_description,
                ARRAY_AGG(STRUCT(
                    sku, price, compare_at_price, barcode, variant_image_url
                )) AS variants
            FROM `{BQ_PROJECT_ID}.{BQ_DATASET_ID}.{BQ_TABLE_ID}`
            WHERE sku IN UNNEST(@skus)
            GROUP BY handle
        """
        rows = client.query(query, job_config=job_config).result()
        products_dict = {}
        for row in rows:
            variants = [
                {
                    "sku": v.get("sku"),
                    "price": v.get("price"),
                    "compare_at_price": v.get("compare_at_price"),
                    "barcode": v.get("barcode"),
                    "variant_image_url": v.get("variant_image_url"),
                }
                for v in row.variants
            ]
            products_dict[row.handle] = {
                "handle": row.handle,
                "title": row.title,
                "collections": row.collections,
                "image1": row.image1,
                "image2": row.image2,
                "image3": row.image3,
                "description": row.description,
                "tags": row.tags,
                "seo_title": row.seo_title,
                "seo_description": row.seo_description,
                "variants": variants,
            }
        products = []
        for sku in sku_list:
            for handle, product in products_dict.items():
                if any(v["sku"] == sku for v in product["variants"]):
                    if product not in products:
                        products.append(product)
                    break
        return jsonify({
            "products": products,
            "count": len(products),
            "message": f"엑셀 SKU {len(sku_list)}개 중 {len(products)}개 제품 매칭 완료"
        })
    except Exception as e:
        return jsonify({"error": f"BigQuery 조회 중 오류 발생: {str(e)}"}), 500
# ── AI 생성 API (Gemini 1.5 Flash 적용) ─────────────────────────
PROMPTS = {
    "description": """Write an engaging product description in English (2-3 sentences) based on the following product info.
Product name: {title}
Collections/Category: {collections}
Existing description: {description}
Product description (English only, 2-3 sentences, no preamble):""",
    "seo_description": """Generate an SEO meta description for the following product. Maximum 160 characters, include key features and a call to action.
Product name: {title}
Collections/Category: {collections}
Description: {description}
SEO meta description (English only, 160 characters max, output only the description, no other text):""",
    "image_metafield": """Generate a concise, SEO-friendly text value for the image metafield "{meta_key}" of the following product image.
Product name: {title}
Collections/Category: {collections}

Value (English only, concise, output only the value, no other text):""",
    "category": """Based on the following product info, select the single most appropriate Shopify Standard Product Category, following Shopify's official product taxonomy (e.g. "Apparel & Accessories > Clothing > Shirts & Tops", "Electronics > Audio > Headphones"). Choose the most specific accurate category path.
Product name: {title}
Collections/Category: {collections}
Description: {description}

Shopify category (output only the full category path using ">" separators, no explanation, no other text):""",
}
@app.route("/api/generate", methods=["POST"])
def api_generate():
    try:
        data = request.get_json(force=True)
        field = data.get("field")

        if field not in PROMPTS:
            return jsonify({"error": f"알 수 없는 필드: {field}"}), 400
        prompt = PROMPTS[field].format(
            title=data.get("title", ""),
            collections=data.get("collections", "") or "Uncategorized",
            description=(data.get("description", "") or "None")[:300],
            meta_key=data.get("meta_key", ""),
        )
        client = get_gemini_client()
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
        )
        return jsonify({"field": field, "text": response.text.strip()})

    except Exception as e:
        # 오류가 발생하더라도 프론트엔드가 뻗지 않도록 무조건 JSON으로 응답합니다.
        err_msg = str(e)
        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
            return jsonify({"error": "현재 Google AI API 서버 트래픽이 많습니다. 잠시 후 다시 시도해 주세요."}), 429
        return jsonify({"error": f"생성 실패: {err_msg}"}), 500
# ── 이미지 정보 / Alt Text API (handle 기반, 실제 Shopify 이미지 조회) ──────
@app.route("/api/image_info/<path:handle>/<int:index>", methods=["GET"])
def api_image_info(handle, index):
    """제품 handle과 이미지 순번(1,2,3)으로 실제 Shopify 이미지 id/url/altText를 조회.
    Shopify 연동이 없거나 매칭되는 이미지가 없으면 image는 null로 응답한다.
    """
    try:
        info = get_shopify_product_images(handle)
        images = info.get("images", [])
        image = images[index - 1] if 0 < index <= len(images) else None
        return jsonify({"product_id": info.get("product_id"), "image": image})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/product_images/<path:handle>", methods=["GET"])
def api_product_images(handle):
    """Shopify에 등록된 해당 제품의 전체 이미지 목록을 반환.
    BigQuery에는 이미지가 3개(product_main_image/gallery_2/gallery_3)까지만 있지만,
    Shopify에는 그보다 많은 이미지가 있을 수 있으므로 화면의 화살표 슬라이더가
    3개를 넘어서도 계속 넘겨볼 수 있도록 이 API로 전체 목록을 제공한다.
    """
    try:
        info = get_shopify_product_images(handle)
        images = info.get("images", [])
        result = [
            {"index": i + 1, "url": img["url"], "alt_text": img.get("alt_text", "")}
            for i, img in enumerate(images)
        ]
        return jsonify({"product_id": info.get("product_id"), "images": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/update_image_alt_text", methods=["POST"])
def api_update_image_alt_text():
    """Shopify 제품 이미지의 실제 altText 필드를 업데이트 (productImageUpdate)."""
    if not SHOPIFY_STORE_URL or not SHOPIFY_ACCESS_TOKEN:
        return jsonify({"error": "Shopify 설정이 없습니다."}), 500
    data = request.get_json(force=True)
    product_id = data.get("product_id")
    image_id = data.get("image_id")
    alt_text = data.get("alt_text", "")
    if not product_id or not image_id:
        return jsonify({"error": "필수 필드가 없습니다."}), 400
    try:
        mutation = """
        mutation productImageUpdate($productId: ID!, $image: ImageInput!) {
          productImageUpdate(productId: $productId, image: $image) {
            image {
              id
              altText
            }
            userErrors {
              field
              message
            }
          }
        }
        """
        variables = {
            "productId": product_id,
            "image": {"id": image_id, "altText": alt_text},
        }
        headers = {
            "X-Shopify-Access-Token": SHOPIFY_ACCESS_TOKEN,
            "Content-Type": "application/json"
        }
        url = f"{SHOPIFY_STORE_URL}/admin/api/2024-01/graphql.json"
        response = requests.post(
            url, json={"query": mutation, "variables": variables}, headers=headers, timeout=10
        )
        result = response.json()
        if "errors" in result:
            return jsonify({"error": result["errors"][0].get("message", "알 수 없는 오류")}), 500
        user_errors = ((result.get("data") or {}).get("productImageUpdate") or {}).get("userErrors") or []
        if user_errors:
            return jsonify({"error": user_errors[0].get("message", "알 수 없는 오류")}), 500
        return jsonify({"success": True, "data": result.get("data")})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
# ── 제품 저장 (JSON 스냅샷 → Google Drive 로그) ────────────
@app.route("/api/save_product", methods=["POST"])
def api_save_product():
    data = request.get_json(force=True)
    handle = data.get("handle")
    fields = data.get("fields", {})

    if not handle:
        return jsonify({"error": "handle이 없습니다."}), 400

    try:
        entry = append_log_entry(handle, fields)
        return jsonify({"success": True, "handle": handle, "changed_at": entry["changed_at"]})
    except Exception as e:
        return jsonify({"error": f"Google Drive 저장 실패: {str(e)}"}), 500


# ── 제품별 저장 히스토리 조회 ──────────────────────────────
@app.route("/api/product_log/<path:handle>", methods=["GET"])
def api_product_log(handle):
    try:
        entries = read_all_log_entries()
        history = [e for e in entries if e.get("handle") == handle]
        history.sort(key=lambda e: e.get("changed_at", ""), reverse=True)
        return jsonify({"handle": handle, "history": history[:50]})
    except Exception as e:
        return jsonify({"error": f"히스토리 조회 실패: {str(e)}"}), 500


# ── 전체 저장 히스토리 조회 (연/월/일 트리용) ──────────────
@app.route("/api/all_logs", methods=["GET"])
def api_all_logs():
    try:
        limit = int(request.args.get("limit", 1000))
        entries = read_all_log_entries()
        entries_sorted = sorted(entries, key=lambda e: e.get("changed_at", ""), reverse=True)
        return jsonify({"logs": entries_sorted[:limit], "count": len(entries_sorted)})
    except Exception as e:
        return jsonify({"error": f"히스토리 조회 실패: {str(e)}"}), 500


# ── 프론트엔드 서빙 ───────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("static", "index.html")
if __name__ == "__main__":
    print(f"\n🚀 대시보드 실행 중 (Gemini 3.6 Flash 엔진): http://localhost:5001\n")
    app.run(host="0.0.0.0", port=5001, debug=True)