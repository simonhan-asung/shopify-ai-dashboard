# Shopify 제품 정보 AI 생성 도구

Shopify 스토어의 모든 제품 정보를 조회하고, OpenAI를 사용해 빈 칸을 자동으로 채워주는 Python CLI 도구입니다.

## 🎯 주요 기능

- **제품 조회**: Shopify의 모든 제품을 빠르게 확인
- **제품 상세정보**: 개별 제품의 모든 정보 (사진, Variants, 설명 등) 확인
- **AI 자동 생성**:
  - 📝 **설명**: 상품명과 카테고리로 매력적인 상품 설명 생성
  - 🏷️ **태그**: 상품을 분류하기 위한 적절한 태그 생성
  - 🔍 **SEO 메타데이터**: 검색 엔진 최적화된 메타 제목 및 설명 생성
- **이미지 관리**: 최대 3개의 제품 이미지 확인
- **Variants 관리**: 제품 변형(색상, 사이즈 등) 조회 및 관리
- **일괄 처리**: 여러 제품의 정보를 한 번에 생성
- **자동 업데이트**: 생성된 정보를 Shopify에 자동으로 저장

## 📋 설치 및 설정

### 1. 설치

```bash
# 저장소 클론 또는 파일 다운로드
cd shopify-ai-product-tool

# 필요한 패키지 설치
pip install -r requirements.txt
```

### 2. API 키 설정

#### 2.1 Shopify API 키 획득

1. Shopify 관리자 패널 접속: `https://your-store.myshopify.com/admin`
2. **설정** → **앱 및 통합** → **앱과 통합 개발**
3. **관리자 API 액세스 토큰** 생성
4. **필요한 권한**:
   - `read_products`: 제품 읽기
   - `write_products`: 제품 수정

#### 2.2 OpenAI API 키 획득

1. [OpenAI 플랫폼](https://platform.openai.com) 접속
2. **API Keys** → **Create new secret key**
3. API 키 복사

#### 2.3 환경 변수 설정

`.env` 파일 생성 (`.env.example` 참고):

```bash
# .env 파일
SHOPIFY_STORE_URL=your-store.myshopify.com
SHOPIFY_ACCESS_TOKEN=shpat_xxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
```

또는 CLI의 대화형 설정 사용:

```bash
python main.py config-setup
```

## 💻 사용 방법

### 기본 명령어

#### 1. 제품 목록 조회

모든 제품을 목록으로 확인하고, 어떤 필드가 빈지 확인합니다.

```bash
python main.py list-products --limit 20
```

**옵션**:
- `--limit`: 표시할 제품 수 (기본값: 10)

**출력 예시**:
```
ID        상품명                      이미지  Variants  빈 칸
────────  ────────────────────────  ────  ────────  ──────────────
12345678  블루 스니커즈                 2    3      설명, 태그
87654321  레드 셔츠                     3    2      ✓
```

#### 2. 특정 제품 상세 정보 조회

```bash
python main.py view-product 12345678
```

**출력**: 제품명, 설명, 태그, SEO 정보, 이미지, Variants 등 모든 정보

#### 3. 제품 이미지 확인

```bash
python main.py view-images 12345678
```

최대 3개의 제품 이미지 URL과 Alt 텍스트 표시

#### 4. Variants 관리

```bash
python main.py view-variants 12345678
```

제품의 모든 변형(색상, 사이즈 등) 표시:
- ID
- 제목
- SKU
- 가격
- 재고량

#### 5. 단일 제품 AI 생성

특정 제품의 빈 칸을 AI로 채웁니다.

```bash
# 생성 결과만 보기
python main.py generate-info 12345678

# 생성 후 Shopify에 자동 저장
python main.py generate-info 12345678 --auto-update
```

**생성 항목**:
- 📝 **설명**: 상품명과 카테고리 기반 2-3줄의 매력적인 설명
- 🏷️ **태그**: 5-10개의 분류 태그
- 🔍 **SEO**: 
  - 메타 제목 (최대 60글자)
  - 메타 설명 (최대 160글자)

#### 6. 일괄 처리

여러 제품의 정보를 한 번에 생성합니다.

```bash
# 처음 5개 제품 생성 (저장 안 함)
python main.py generate-batch --batch-size 5

# 처음 10개 제품 생성 후 Shopify에 저장
python main.py generate-batch --batch-size 10 --auto-update
```

**결과**: `generated_products.json` 파일로 저장

### 옵션 설명

| 옵션 | 설명 | 예시 |
|------|------|------|
| `--limit` | 조회 수 제한 | `--limit 50` |
| `--auto-update` | Shopify 자동 업데이트 | `--auto-update` |
| `--batch-size` | 일괄 처리 수 | `--batch-size 20` |

## 📊 출력 예시

### 제품 생성 결과

```
상품명: 프리미엄 무선 이어폰

📝 설명 생성 중...
생성된 설명:
최신 기술과 프리미엉 음질을 결합한 무선 이어폰입니다. 
30시간 배터리, 노이즈 캔슬링, 편안한 착용감으로 
음악 애호가들을 위한 완벽한 선택입니다.

🏷️ 태그 생성 중...
생성된 태그:
무선이어폰, 블루투스, 노이즈캔슬링, 프리미엄 오디오, 
배터리 오래감, 편안한 착용감, 통화 기능

🔍 SEO 메타데이터 생성 중...
메타 제목: 프리미엄 무선 이어폰 - 노이즈 캔슬링 30시간 배터리
메타 설명: 최신 기술의 무선 이어폰. 노이즈 캔슬링, 30시간 배터리, 
          편안한 착용감. 고음질 음악을 어디서나 즐기세요.

✅ Shopify 업데이트 완료!
```

## 🔧 고급 사용법

### Python 스크립트에서 직접 사용

```python
from shopify_utils import ShopifyClient
from openai_utils import AIProductGenerator

# 클라이언트 초기화
shop = ShopifyClient("your-store.myshopify.com", "your_access_token")
ai = AIProductGenerator("your_openai_api_key")

# 모든 제품 조회
products = shop.get_all_products()

# 특정 제품 정보 생성
product = shop.get_product_by_id(123456)
summary = shop.get_product_summary(product)
generated = ai.generate_all(summary)

# 제품 업데이트
shop.update_product(123456, {
    'body_html': generated['description'],
    'tags': generated['tags']
})
```

### 배치 처리 커스터마이징

필터를 추가하여 특정 카테고리만 처리:

```python
products = shop.get_all_products()
filtered = [p for p in products if p.get('product_type') == 'Shoes']

for product in filtered:
    summary = shop.get_product_summary(product)
    generated = ai.generate_all(summary)
    shop.update_product(product['id'], {
        'body_html': generated['description'],
        'tags': generated['tags']
    })
```

## ⚠️ 주의사항

1. **API 비용**: OpenAI API 사용 시 비용이 발생합니다. 대량 처리 전 계정 잔액 확인 필수
2. **기존 정보 덮어쓰기**: `--auto-update` 사용 시 기존 내용이 덮어쓰기될 수 있음
3. **Variants 관리**: 현재 Variants 생성은 지원하지 않으며, 조회/관리만 가능
4. **이미지 제한**: 최대 3개 이미지만 표시 (Shopify의 처음 3개)
5. **텍스트 길이**: SEO 메타데이터는 자동으로 길이 제한에 맞게 생성됨

## 🐛 문제 해결

### "SHOPIFY_STORE_URL이 없습니다" 오류

```bash
# 해결: .env 파일 생성
cp .env.example .env
# .env 파일 편집하여 API 키 입력
```

### OpenAI API 오류

```
Error: OpenAI API error - rate_limit_exceeded
```

**해결**: 요청을 조금 느리게 처리하거나 API 키 사용량 확인

### Shopify API 인증 오류

```
Error: 401 - Invalid access token
```

**해결**: Shopify 관리자 패널에서 새 토큰 생성 및 권한 확인

## 📝 라이선스

MIT License

## 💬 피드백 및 개선

이 도구에 대한 피드백이나 개선 사항은 언제든 제안해주세요!

## 🎓 참고 자료

- [Shopify Admin API 문서](https://shopify.dev/api/admin-rest)
- [OpenAI API 문서](https://platform.openai.com/docs)
- [Python Click 문서](https://click.palletsprojects.com/)
