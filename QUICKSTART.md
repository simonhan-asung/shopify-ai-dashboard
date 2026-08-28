# 🚀 빠른 시작 가이드

Shopify AI 제품 정보 생성 도구를 5분 안에 시작하세요.

## 1️⃣ 설치 (1분)

```bash
# 필수 패키지 설치
pip install -r requirements.txt
```

## 2️⃣ API 키 설정 (2분)

### Shopify API 키 얻기
1. Shopify 관리자 로그인: `https://your-store.myshopify.com/admin`
2. **설정** → **앱 및 통합** → **앱과 통합 개발**
3. **관리자 API 액세스 토큰** 클릭
4. 필요한 권한 선택:
   - ✅ `read_products`
   - ✅ `write_products`
5. 토큰 생성 및 복사

### OpenAI API 키 얻기
1. [platform.openai.com](https://platform.openai.com) 접속
2. **API Keys** → **Create new secret key**
3. API 키 복사 (이 화면을 떠나면 다시 볼 수 없음!)

### .env 파일 생성

`.env.example` 파일을 복사하여 `.env` 파일을 만듭니다:

```bash
cp .env.example .env
```

`.env` 파일을 편집하고 API 키를 입력합니다:

```env
SHOPIFY_STORE_URL=your-store.myshopify.com
SHOPIFY_ACCESS_TOKEN=shpat_xxxxxxxxxxxxxxxx
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxx
```

**또는** 대화형 설정 사용:

```bash
python main.py config-setup
```

## 3️⃣ 첫 실행 (2분)

### 1. 제품 목록 확인

```bash
python main.py list-products --limit 10
```

모든 제품과 빈 칸을 확인합니다.

### 2. 특정 제품 상세 정보

```bash
python main.py view-product 12345678
```

`12345678`을 실제 제품 ID로 변경하세요.

### 3. AI로 정보 생성

```bash
python main.py generate-info 12345678
```

AI가 설명, 태그, SEO 메타데이터를 생성합니다.

### 4. 자동 저장

```bash
python main.py generate-info 12345678 --auto-update
```

생성된 정보를 자동으로 Shopify에 저장합니다.

## 📚 자주 사용하는 명령어

| 명령어 | 설명 |
|--------|------|
| `python main.py list-products` | 모든 제품 목록 |
| `python main.py view-product <ID>` | 제품 상세정보 |
| `python main.py view-images <ID>` | 제품 이미지 (최대 3개) |
| `python main.py view-variants <ID>` | 제품 Variants |
| `python main.py generate-info <ID>` | AI로 정보 생성 |
| `python main.py generate-batch --batch-size 10` | 10개 제품 일괄 생성 |
| `python main.py generate-batch --batch-size 10 --auto-update` | 10개 제품 생성 후 저장 |

## 🎯 실제 사용 시나리오

### 시나리오 1: 새 제품 5개의 정보 생성

```bash
# 1. 제품 목록에서 ID 확인
python main.py list-products --limit 20

# 2. 각 제품마다 정보 생성
python main.py generate-info 123 --auto-update
python main.py generate-info 456 --auto-update
python main.py generate-info 789 --auto-update
```

### 시나리오 2: 특정 카테고리 일괄 처리

`examples.py`의 `example_4_batch_generation_with_filtering()` 참고

### 시나리오 3: 설명이 없는 모든 제품 처리

```bash
python main.py generate-batch --batch-size 50 --auto-update
```

## ⚡ 팁

### 💰 OpenAI API 비용 절감
- 먼저 `--auto-update` 없이 생성하여 결과 확인
- 만족할 때만 `--auto-update` 사용

### 🔍 생성 결과 미리 보기
```bash
# 생성만 하고 저장하지 않음
python main.py generate-info 12345678
```

### 📊 여러 제품 결과 비교
```bash
python main.py generate-batch --batch-size 10
```
결과는 `generated_products.json`에 저장됩니다.

### 🛑 실수 방지
```bash
# 드라이 런 (실제 업데이트 하지 않음)
python main.py generate-batch --batch-size 5
# 결과 확인 후
python main.py generate-batch --batch-size 5 --auto-update
```

## 🆘 문제 해결

### "환경 변수가 없습니다" 오류
```bash
# .env 파일 존재 확인
ls -la .env

# 없으면 생성
cp .env.example .env
# 그 후 API 키 입력
```

### "401 - 인증 오류" (Shopify)
```
✓ Shopify URL이 정확한지 확인
✓ Access Token이 유효한지 확인 (관리자 패널에서 새로 생성)
✓ 권한 확인 (read_products, write_products)
```

### "API rate limit" (OpenAI)
```
✓ 배치 크기를 줄임
✓ 생성 간 대기 시간 추가
✓ OpenAI 계정 잔액 확인
```

## 📖 더 알아보기

- **상세 문서**: [README.md](README.md)
- **고급 사용법**: [examples.py](examples.py)
- **커스터마이징**: [advanced_config.py](advanced_config.py)

## 🎓 다음 단계

1. ✅ 기본 명령어 익히기
2. ✅ 소수 제품으로 테스트
3. ✅ 자동 업데이트 설정
4. ✅ 배치 처리로 전체 제품 처리
5. ✅ 필요시 고급 설정 커스터마이징

---

**문제가 있으신가요?**
- `.env` 파일 설정 다시 확인
- 명령어 뒤에 `--help` 추가하여 도움말 보기
  ```bash
  python main.py generate-info --help
  ```
- [README.md](README.md)의 문제 해결 섹션 확인

**성공! 🎉**

이제 Shopify 제품 정보를 AI로 자동 생성할 준비가 완료되었습니다!
